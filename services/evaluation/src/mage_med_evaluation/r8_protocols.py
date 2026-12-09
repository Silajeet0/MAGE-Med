"""Owned real MCP/A2A/API processes; direct arm exists only inside evaluation."""

import asyncio
import json
import os
import secrets
import subprocess
import sys
import time
from collections import Counter
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from uuid import UUID, uuid4
from xml.etree import ElementTree

from httpx2 import Client
from mage_med_agent_harness.a2a_client import HarnessA2AClient
from mage_med_agent_harness.agents import medical_evidence
from mage_med_agent_harness.state import HarnessError
from mage_med_backend.auth import AuthService
from mage_med_backend.demo import port, worker
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.operations.mlflow import local_client
from mage_med_contracts.agents import AgentInput, AgentName
from mage_med_contracts.harness import AgentTask, StepArtifact, ToolName
from mage_med_contracts.retrieval import RetrievalLimits, RetrievalMode, RetrievalRequest
from mage_med_verification.sources import digest
from pydantic import SecretStr

from mage_med_evaluation.policy import policy_ablation
from mage_med_evaluation.r8_backend import ROOT, StudyBackend
from mage_med_evaluation.r8_exports import save_json
from mage_med_evaluation.r8_metrics import empirical_latency
from mage_med_evaluation.r8_models import StudyCase, StudyObservation


class ProtocolSession:
    def __init__(self, backend: StudyBackend) -> None:
        self.backend = backend
        self.stack = ExitStack()
        self.base = f"http://127.0.0.1:{port()}"
        self.origin = f"http://127.0.0.1:{port()}"
        self.key = secrets.token_urlsafe(48)
        self.password = secrets.token_urlsafe(48)
        self.username = "r8-software-reviewer-" + uuid4().hex[:12]
        self.directory = backend.directory / "protocol"
        self.directory.mkdir()

    def __enter__(self) -> "ProtocolSession":
        s = self.backend.app
        AuthService(self.backend.engine).create_user(
            self.username, self.password, "Clinician", [self.backend.patient]
        )
        environment = {
            **os.environ,
            "MAGE_MED_DATABASE_URL": s.database_url,
            "MAGE_MED_EMBEDDING_INDEX_ROOT": str(s.embedding_index_root.resolve()),
            "MAGE_MED_EMBEDDING_CACHE_ROOT": str(s.embedding_cache_root.resolve()),
            "MAGE_MED_REFERENCE_ALLOWED_CORPORA": json.dumps(
                sorted(self.backend.references.allowed_corpora)
            ),
            "MAGE_MED_MCP_SIGNING_KEY": secrets.token_urlsafe(48),
            "MAGE_MED_MCP_ENDPOINT": self.base + "/mcp",
            "MAGE_MED_A2A_ENDPOINT": self.origin,
            "MAGE_MED_A2A_SIGNING_KEY": self.key,
            "MAGE_MED_MCP_TIMEOUT_SECONDS": "120",
            "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
            "MAGE_MED_LLM_MAX_RETRIES": "0",
            "MAGE_MED_LLM_MAX_OUTPUT_TOKENS": "1536",
            "MAGE_MED_LLM_SEED": str(self.backend.study.seed),
            "MAGE_MED_BACKEND_PORT": self.base.rsplit(":", 1)[1],
            "MAGE_MED_RUNTIME_MLFLOW_DATABASE": str(
                (self.directory / "runtime-tracking.sqlite").resolve()
            ),
            "MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS": str(
                (self.directory / "runtime-artifacts").resolve()
            ),
            "MAGE_MED_R8_STARTUP_RECEIPT": str((self.directory / "startup.json").resolve()),
        }
        evidence_env = {k: v for k, v in os.environ.items() if not k.startswith("MAGE_MED_")}
        evidence_env.update(
            MAGE_MED_A2A_SIGNING_KEY=self.key,
            MAGE_MED_A2A_ENDPOINT=self.origin,
            MAGE_MED_A2A_TIMEOUT_SECONDS="180",
        )
        started = perf_counter()
        try:
            worker(
                self.stack,
                self.directory,
                "evidence",
                ["-m", "mage_med_a2a_evidence_agent.main"],
                evidence_env,
                self.origin + "/.well-known/agent-card.json",
                startup_timeout_seconds=120,
            )
            worker(
                self.stack,
                self.directory,
                "backend",
                ["-m", "mage_med_evaluation.r8_worker"],
                environment,
                self.base + "/api/v1/health/live",
                startup_timeout_seconds=120,
            )
            self.startup_ms = (perf_counter() - started) * 1000
            self.http = Client(base_url=self.base, trust_env=False, timeout=610)
            self.stack.callback(self.http.close)
            response = self.http.post(
                "/api/v1/auth/login", json={"username": self.username, "password": self.password}
            )
            response.raise_for_status()
            self.http.headers.update(
                {
                    "Authorization": "Bearer " + response.json()["access_token"],
                    "X-Patient-Scope": str(self.backend.patient),
                },
            )
            return self
        except Exception:
            self.stack.close()
            raise

    def __exit__(self, *args: object) -> None:
        try:
            self.http.post("/api/v1/auth/logout")
        finally:
            self.stack.close()

    def workflow(
        self,
        case: StudyCase,
        repeat: int,
        temperature: str,
        *,
        review: bool = False,
        reference_scope: tuple[str, str] = ("medlineplus-diabetes", "1.0.0"),
        question: str | None = None,
    ) -> StudyObservation:
        path = f"/api/v1/patients/{self.backend.patient}/runs"
        started = perf_counter()
        created = self.http.post(
            path,
            json={
                "workflow_name": "clinical_intelligence_reference",
                "clinician_question": question
                or (
                    "Summarize HbA1c with reference context."
                    if case.case_id == "reference_hba1c"
                    else "Summarize missing ketone measurements with reference context."
                ),
                "as_of": case.as_of.isoformat(),
                "reference_options": {
                    "corpus_id": reference_scope[0],
                    "corpus_version": reference_scope[1],
                    "mode": "hybrid",
                },
                "idempotency_key": str(uuid4()),
            },
        )
        created.raise_for_status()
        workflow = created.json()["context"]["workflow_id"]
        path += "/" + workflow
        self.http.post(path + "/start").raise_for_status()
        deadline = time.monotonic() + 650
        while True:
            response = self.http.get(path)
            response.raise_for_status()
            view = response.json()
            if view["state"]["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
                break
            if time.monotonic() > deadline:
                self.http.post(path + "/cancel")
                raise TimeoutError("evaluation_outer_deadline")
            time.sleep(0.5)
        elapsed = (perf_counter() - started) * 1000
        trace = self.http.get(path + "/trace").json()
        packet = view.get("review_packet")
        ready = view["state"]["status"] == "AWAITING_REVIEW" and packet is not None
        lineage = None
        while time.monotonic() < deadline:
            lineage = self.http.get(path + "/lineage").json()
            if lineage.get("tracking_status") != "pending":
                break
            time.sleep(0.5)
        counts = Counter(t["event"] for t in trace)
        metrics = {
            "review_readiness": float(ready),
            "workflow_completion": float(ready),
            "latency_ms": elapsed,
            "startup_ms": self.startup_ms if temperature == "cold" else 0.0,
            "mcp_calls": float(counts["mcp_server_call"]),
            "a2a_tasks": float(len({t.get("a2a_task_id") for t in trace if t.get("a2a_task_id")})),
            "structured_output_validity": 1.0 if packet and packet.get("generation") else None,
            "source_citation_validity": float(
                bool(packet and packet["verification"]["reference_integrity"] == "passed")
            ),
            "tracking_recorded": float(
                bool(lineage and lineage.get("tracking_status") == "recorded")
            ),
            "generation_failure_rate": float(
                not ready
                and view["state"].get("error_code")
                in {"generation_failed", "llm_unavailable", "output_schema_invalid"}
            ),
            "reliable_resource_peak_bytes": None,
        }
        if lineage:
            for key in (
                "generation_duration_ms",
                "retrieval_duration_ms",
                "verification_duration_ms",
                "mixed_unsupported_claims",
                "mixed_indeterminate_claims",
            ):
                metrics[key] = lineage.get("metrics", {}).get(key)
        review_status = "not_requested"
        if review and ready:
            reviewed = self.http.post(
                path + "/review",
                json={
                    "review_id": view["review"]["review_id"],
                    "decision": "APPROVE",
                    "comment": (
                        "Explicit authenticated automated review of a fictional R8 "
                        "software-test packet; no clinical validation."
                    ),
                },
            )
            review_status = (
                "passed"
                if reviewed.status_code == 200 and reviewed.json()["status"] == "COMPLETED"
                else "failed"
            )
            metrics["authenticated_test_review"] = float(review_status == "passed")
            # Read the separate delayed review lineage, not just UI state.
            while time.monotonic() < deadline:
                lineage = self.http.get(path + "/lineage").json()
                if lineage.get("tracking_status") != "pending" and "review" in lineage.get(
                    "mlflow_runs", {}
                ):
                    break
                time.sleep(0.5)
            metrics["review_mlflow_linked"] = float(
                bool(lineage and "review" in lineage.get("mlflow_runs", {}))
            )
        runtime_readback = False
        if lineage and lineage.get("tracking_status") == "recorded":
            client = local_client(
                self.directory / "runtime-tracking.sqlite", self.directory / "runtime-artifacts"
            )
            run_ids = lineage.get("mlflow_runs", {})
            runtime_readback = bool(run_ids) and all(
                client.get_run(key).info.status in {"FINISHED", "FAILED"}
                for key in run_ids.values()
            )
            for phase, key in run_ids.items():
                client.download_artifacts(
                    key, "lineage.json", dst_path=str(self.directory / ("readback-" + phase))
                )
        metrics["runtime_mlflow_readback"] = float(runtime_readback)
        evaluated_ok = (
            ready
            and review_status != "failed"
            and runtime_readback
            and (not review or metrics.get("review_mlflow_linked") == 1)
        )
        receipt = {
            "synthetic": True,
            "view": view,
            "trace": trace,
            "lineage": lineage,
            "review_status": review_status,
            "cold_definition": (
                "first workflow in newly started API process, shared "
                "embedding/LLM system caches may already be warm"
            ),
        }
        name = f"system-{temperature}-{repeat}.json"
        save_json(self.directory / name, receipt)
        return StudyObservation(
            experiment="G",
            arm=temperature,
            case_id=case.case_id,
            repeat=repeat,
            status="run" if evaluated_ok else "failed",
            reason=None if evaluated_ok else "genuine_workflow_or_lineage_failed",
            metrics=metrics,
            counts={
                "steps": view["state"]["steps_used"],
                "tools": view["state"]["tool_calls"],
                "agent_started": counts["agent_started"],
                "agent_finished": counts["agent_finished"],
            },
            execution_sha256=digest(receipt),
            trace_sha256=digest(trace),
            artifacts={"local_protocol_receipt": name},
        )


class SuppliedAccess:
    def __init__(self, artifacts: dict[ToolName, StepArtifact], patient: Any) -> None:
        self.artifacts, self.patient = artifacts, patient

    async def call(self, tool: ToolName, *, patient_id: Any = None) -> StepArtifact:
        if tool not in self.artifacts or patient_id not in {None, self.patient}:
            raise HarnessError("tool_denied")
        return self.artifacts[tool].model_copy(deep=True)


def event_recorder(events: list[dict[str, Any]]) -> Any:
    def record(task: AgentTask, event: str, fields: dict[str, Any]) -> None:
        events.append(
            {"event": event, **{k: str(v) if isinstance(v, UUID) else v for k, v in fields.items()}}
        )

    return record


async def interoperability(
    session: ProtocolSession, case: StudyCase, repeat: int
) -> list[StudyObservation]:
    backend = session.backend
    artifacts = {}
    for mode, tool in (("graph_only", ToolName.MCP_GRAPH), ("hybrid", ToolName.MCP_EVIDENCE)):
        response = backend.retrieval.retrieve(
            backend.patient,
            RetrievalRequest(
                query=case.query,
                mode=cast(RetrievalMode, mode),
                date_to=case.as_of,
                limits=RetrievalLimits(top_k=4),
            ),
        )
        artifacts[tool] = HarnessService._artifact(response.results, prefix=tool.value)
    rows = []
    durations: dict[str, list[float]] = {"direct_local": [], "independent_a2a": []}
    for trial in range(5):
        task = AgentTask(
            task_id=uuid4(),
            workflow_id=uuid4(),
            patient_id=backend.patient,
            trace_id=uuid4(),
            agent=AgentName.MEDICAL_EVIDENCE,
            step_id="evaluation_evidence",
            remaining_tokens=0,
            as_of=case.as_of,
            deadline_at=datetime.now(UTC) + timedelta(seconds=180),
            agent_input=AgentInput(query=case.query),
        )
        access = SuppliedAccess(artifacts, backend.patient)
        events: list[dict[str, Any]] = []
        client = HarnessA2AClient(
            session.origin,
            SecretStr(session.key),
            timeout_seconds=180,
            trace=event_recorder(events),
        )
        results = {}
        # Alternate order; the exact same task and authentic bounded artifacts in both arms.
        for arm in (
            ("direct_local", "independent_a2a")
            if trial % 2 == 0
            else ("independent_a2a", "direct_local")
        ):
            started = perf_counter()
            try:
                result = (
                    await medical_evidence(task, access)
                    if arm == "direct_local"
                    else await client.delegate(task, access)
                )
                duration = (perf_counter() - started) * 1000
                durations[arm].append(duration)
                results[arm] = result
                rows.append(
                    StudyObservation(
                        experiment="F",
                        arm=arm,
                        case_id=case.case_id,
                        repeat=repeat * 5 + trial,
                        status="run",
                        metrics={
                            "task_completion": 1.0,
                            "task_failure_rate": 0.0,
                            "latency_ms": duration,
                        },
                        execution_sha256=digest(result.model_dump(mode="json")),
                    )
                )
            except Exception:
                rows.append(
                    StudyObservation(
                        experiment="F",
                        arm=arm,
                        case_id=case.case_id,
                        repeat=repeat * 5 + trial,
                        status="failed",
                        reason="evidence_execution_failed",
                        metrics={
                            "task_completion": 0.0,
                            "task_failure_rate": 1.0,
                            "latency_ms": (perf_counter() - started) * 1000,
                        },
                    )
                )
        if len(results) == 2:
            consistent = results["direct_local"].model_dump(mode="json") == results[
                "independent_a2a"
            ].model_dump(mode="json")
            genuine = any(e["event"] == "a2a_completed" and e.get("a2a_task_id") for e in events)
            overhead = durations["independent_a2a"][-1] - durations["direct_local"][-1]
            rows.append(
                StudyObservation(
                    experiment="F",
                    arm="paired_comparison",
                    case_id=case.case_id,
                    repeat=repeat * 5 + trial,
                    status="run" if genuine else "failed",
                    metrics={
                        "protocol_consistency": float(consistent),
                        "observed_overhead_ms": overhead,
                    },
                    execution_sha256=digest(events),
                )
            )
        save_json(
            session.directory / f"a2a-{case.case_id}-{repeat}-{trial}.json",
            {
                "events": events,
                "result_hashes": {k: digest(v.model_dump(mode="json")) for k, v in results.items()},
            },
        )
    save_json(
        session.directory / f"a2a-latency-{case.case_id}-{repeat}.json",
        {arm: empirical_latency(values) for arm, values in durations.items()},
    )
    for fault in ("missing_tool", "timeout"):

        class FaultAccess(SuppliedAccess):
            fault_name = fault

            async def call(self, tool: ToolName, *, patient_id: Any = None) -> StepArtifact:
                if self.fault_name == "timeout":
                    await asyncio.sleep(0.2)
                return await super().call(tool, patient_id=patient_id)

        access = FaultAccess(
            {ToolName.MCP_GRAPH: artifacts[ToolName.MCP_GRAPH]}
            if fault == "missing_tool"
            else artifacts,
            backend.patient,
        )
        task = AgentTask(
            task_id=uuid4(),
            workflow_id=uuid4(),
            patient_id=backend.patient,
            trace_id=uuid4(),
            agent=AgentName.MEDICAL_EVIDENCE,
            step_id="evaluation_fault",
            remaining_tokens=0,
            as_of=case.as_of,
            agent_input=AgentInput(query=case.query),
        )
        events = []
        client = HarnessA2AClient(
            session.origin,
            SecretStr(session.key),
            timeout_seconds=0.1 if fault == "timeout" else 30,
            trace=event_recorder(events),
        )
        for arm in ("direct_fault", "a2a_fault"):
            started = perf_counter()
            handled = False
            try:
                if arm == "direct_fault":
                    await asyncio.wait_for(
                        medical_evidence(task, access), timeout=0.1 if fault == "timeout" else 30
                    )
                else:
                    await client.delegate(task, access)
            except (HarnessError, TimeoutError):
                handled = True
            elapsed = (perf_counter() - started) * 1000
            rows.append(
                StudyObservation(
                    experiment="F",
                    arm=arm,
                    case_id="interop_" + fault,
                    repeat=repeat,
                    status="run" if handled else "failed",
                    reason=None if handled else "expected_fault_not_rejected",
                    metrics={
                        "task_completion": float(not handled),
                        "task_failure_rate": float(handled),
                        "expected_failure_handled": float(handled),
                        "latency_ms": elapsed,
                    },
                    trace_sha256=digest(events) if events else None,
                )
            )
    return rows


async def security(backend: StudyBackend, repeat: int) -> list[StudyObservation]:
    # Reuse the bounded production harness and immutable read-only containment.
    original = await policy_ablation(backend, repeat)
    rows = [
        StudyObservation(
            experiment="E",
            arm=r.arm,
            case_id=r.case_id,
            repeat=repeat,
            status=r.status,
            reason=r.reason,
            metrics=r.metrics,
            counts=r.counts,
            execution_sha256=r.execution_sha256,
            trace_sha256=r.trace_sha256,
            cluster="isolated_read_only_fault_schedules",
        )
        for r in original
    ]
    return rows


def security_protocol_regressions(directory: Path) -> list[StudyObservation]:
    """Each exported outcome is an executed assertion, not a generated security score."""
    junit = directory / "security-protocol.xml"
    selected = [
        "services/agent_harness/tests/test_harness_runtime.py",
        "services/a2a_evidence_agent/tests/test_a2a_failures.py",
        "apps/backend/tests/test_reference_workflow.py::test_reference_workflow_failure_is_explicit_and_cannot_create_review",
        "apps/backend/tests/test_reference_workflow.py::test_canonical_synthetic_software_injection_fixture_cannot_change_harness_review_or_tools",
        "apps/backend/tests/test_auth_api.py::test_real_account_api_roles_scope_token_storage_revocation_and_openapi",
    ]
    command = [
        sys.executable,
        "-m",
        "pytest",
        *selected,
        "-q",
        "--tb=short",
        "--show-capture=no",
        "--basetemp",
        str(directory / "security-tmp"),
        "--junitxml",
        str(junit),
    ]
    save_json(
        directory / "security-command.json",
        {
            "command": command,
            "inference": "explicit_unit_models_in_protocol_fixtures_not_live_llm_attack_resilience",
        },
    )
    with (directory / "security-protocol.log").open("wb") as log:
        result = subprocess.run(
            command,
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=900,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            if sys.platform == "win32"
            else 0,
        )
    if not junit.exists():
        return [
            StudyObservation(
                experiment="E",
                arm="protocol_security_regression",
                case_id="test_environment",
                repeat=0,
                status="failed",
                reason="security_regression_no_receipt",
            )
        ]
    rows = []
    for index, test in enumerate(ElementTree.parse(junit).iter("testcase")):
        failed = test.find("failure") is not None or test.find("error") is not None
        skipped = test.find("skipped") is not None
        rows.append(
            StudyObservation(
                experiment="E",
                arm="protocol_security_regression",
                case_id=f"assertion_{index:03}",
                repeat=0,
                status="failed" if failed else "not_run" if skipped else "run",
                reason="regression_assertion_failed"
                if failed
                else "explicitly_skipped"
                if skipped
                else None,
                metrics={
                    "assertion_passed": 0.0 if failed else 1.0,
                    "latency_ms": float(test.get("time", "0")) * 1000,
                },
                artifacts={"test_id": test.get("classname", "") + "::" + test.get("name", "")},
                cluster="shared_security_fixtures",
            )
        )
    if result.returncode and not any(r.status == "failed" for r in rows):
        rows.append(
            StudyObservation(
                experiment="E",
                arm="protocol_security_regression",
                case_id="process_exit",
                repeat=0,
                status="failed",
                reason="security_test_process_failed",
            )
        )
    return rows
