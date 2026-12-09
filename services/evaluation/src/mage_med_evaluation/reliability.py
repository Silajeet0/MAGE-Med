"""Genuine independent MCP/A2A workers and controlled local-outage schedules."""

import json
import os
import secrets
import socket
import time
from contextlib import ExitStack
from time import perf_counter
from uuid import UUID, uuid4

from httpx2 import Client
from mage_med_backend.auth import AuthService
from mage_med_contracts.harness import WorkflowView
from mage_med_verification.sources import digest

from mage_med_evaluation.backend import ResearchBackend
from mage_med_evaluation.research_models import Observation

DEFAULT_SCENARIOS = (
    "healthy",
    "missing_notes",
    "missing_structured_history",
    "a2a_outage",
    "a2a_recovery",
)
ROBUSTNESS_PROFILE_VERSION = "system-robustness-1.0.1"


def _choose_port(used: set[int]) -> int:
    """Choose distinct ephemeral ports; a closing prior worker must not be reused."""
    from mage_med_backend.demo import port

    for _ in range(32):
        candidate = port()
        if candidate not in used:
            used.add(candidate)
            return candidate
    raise RuntimeError("probe_port_allocation_failed")


def reliability(
    backend: ResearchBackend,
    repeat: int,
    *,
    scenarios: tuple[str, ...] = DEFAULT_SCENARIOS,
    question: str | None = None,
    as_of: str = "2026-11-27T00:00:00Z",
) -> list[Observation]:
    from mage_med_backend.demo import worker

    if (
        not scenarios
        or len(set(scenarios)) != len(scenarios)
        or not set(scenarios) <= set(DEFAULT_SCENARIOS) | {"missing_labs", "llm_outage"}
        or (
            "a2a_recovery" in scenarios
            and (
                "a2a_outage" not in scenarios
                or scenarios.index("a2a_outage") > scenarios.index("a2a_recovery")
            )
        )
    ):
        raise ValueError("invalid_reliability_scenarios")
    directory = backend.directory / f"reliability-{repeat}"
    directory.mkdir()
    (directory / "profile.json").write_text(
        json.dumps(
            {
                "profile": "research-reliability-1.0.0"
                if scenarios == DEFAULT_SCENARIOS
                else ROBUSTNESS_PROFILE_VERSION,
                "scenarios": scenarios,
                "synthetic": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    mcp_key, a2a_key, password = (secrets.token_urlsafe(48) for _ in range(3))
    username = f"eval-{uuid4().hex[:12]}"
    AuthService(backend.engine).create_user(username, password, "Clinician", [backend.patient])
    env = {
        **os.environ,
        "MAGE_MED_DATABASE_URL": backend.app.database_url,
        "MAGE_MED_EMBEDDING_INDEX_ROOT": str(backend.app.embedding_index_root.resolve()),
        "MAGE_MED_EMBEDDING_CACHE_ROOT": str(backend.app.embedding_cache_root.resolve()),
        "MAGE_MED_MCP_SIGNING_KEY": mcp_key,
        "MAGE_MED_MCP_TIMEOUT_SECONDS": "120",
        "MAGE_MED_A2A_SIGNING_KEY": a2a_key,
        "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
        "MAGE_MED_LLM_SEED": str(backend.settings.seed),
        "MAGE_MED_LLM_MAX_OUTPUT_TOKENS": str(backend.settings.workflow_output_tokens),
        "MAGE_MED_LLM_MAX_RETRIES": "0",
    }
    evidence_env = {
        key: value for key, value in os.environ.items() if not key.startswith("MAGE_MED_")
    }
    evidence_env.update(
        {
            key: env[key]
            for key in (
                "MAGE_MED_A2A_SIGNING_KEY",
                "MAGE_MED_A2A_TIMEOUT_SECONDS",
            )
        }
    )
    rows = []
    outage_observed = False
    used_ports: set[int] = set()
    for scenario in scenarios:
        scenario_dir = directory / scenario
        scenario_dir.mkdir()
        backend_port, a2a_port = _choose_port(used_ports), _choose_port(used_ports)
        base, origin = f"http://127.0.0.1:{backend_port}", f"http://127.0.0.1:{a2a_port}"
        (scenario_dir / "transport.json").write_text(
            json.dumps(
                {
                    "backend_port": backend_port,
                    "a2a_port": a2a_port,
                }
            ),
            encoding="utf-8",
        )
        environment = dict(env)
        environment.update(MAGE_MED_MCP_ENDPOINT=base + "/mcp", MAGE_MED_A2A_ENDPOINT=origin)
        current_evidence_env = {**evidence_env, "MAGE_MED_A2A_ENDPOINT": origin}
        if scenario in {"a2a_outage", "llm_outage"}:
            # Keep a bound non-listening socket for the whole trial: no other process
            # can accidentally turn this deterministic outage into an available service.
            reserved = socket.socket()
            reserved.bind(("127.0.0.1", 0))
            key = (
                "MAGE_MED_A2A_ENDPOINT" if scenario == "a2a_outage" else "MAGE_MED_OLLAMA_BASE_URL"
            )
            environment[key] = f"http://127.0.0.1:{reserved.getsockname()[1]}"
        else:
            reserved = None
        scenario_started = perf_counter()
        try:
            with ExitStack() as stack:
                if scenario != "a2a_outage":
                    worker(
                        stack,
                        scenario_dir,
                        "evidence",
                        ["-m", "mage_med_a2a_evidence_agent.main"],
                        current_evidence_env,
                        origin + "/.well-known/agent-card.json",
                    )
                worker(
                    stack,
                    scenario_dir,
                    "backend",
                    [
                        "-m",
                        "uvicorn",
                        "mage_med_backend.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(backend_port),
                        "--no-access-log",
                    ],
                    environment,
                    base + "/api/v1/health/live",
                )
                # Missing-modality scenarios use a distinct synthetic import, not deletion
                # or mutation of the healthy clinical chart. The normal validators run.
                if scenario in {"missing_notes", "missing_structured_history", "missing_labs"}:
                    target = prepare_missing(backend, scenario, repeat)
                    if scenario == "missing_labs":
                        from mage_med_backend.graph_sync import GraphSyncService
                        from mage_med_contracts.embeddings import EmbeddingScope

                        GraphSyncService(backend.engine, backend.graph).synchronize(
                            patient_id=target
                        )
                        backend.embedding.build(EmbeddingScope(kind="patient", patient_id=target))
                else:
                    target = backend.patient
                AuthService(backend.engine).create_user(
                    username + "-" + scenario, password, "Clinician", [target]
                )
                with Client(base_url=base, trust_env=False, timeout=10) as client:
                    login = client.post(
                        "/api/v1/auth/login",
                        json={"username": username + "-" + scenario, "password": password},
                    )
                    login.raise_for_status()
                    headers = {
                        "Authorization": "Bearer " + login.json()["access_token"],
                        "X-Patient-Scope": str(target),
                    }
                    path = f"/api/v1/patients/{target}/runs"
                    before = backend.store.snapshot(target).fingerprint
                    started = perf_counter()
                    created = client.post(
                        path,
                        headers=headers,
                        json={
                            "workflow_name": "clinical_intelligence",
                            "clinician_question": question
                            or (
                                "Summarize fictional 44054006 diabetes condition history "
                                "and identify missing laboratory records."
                                if scenario == "missing_labs"
                                else "Summarize fictional 4548-4 HbA1c and penicillin history."
                            ),
                            "idempotency_key": str(uuid4()),
                            "as_of": as_of,
                        },
                    )
                    created.raise_for_status()
                    path += "/" + created.json()["context"]["workflow_id"]
                    client.post(path + "/start", headers=headers).raise_for_status()
                    deadline = time.monotonic() + backend.app.clinical_workflow_timeout_seconds + 20
                    while time.monotonic() < deadline:
                        response = client.get(path, headers=headers)
                        response.raise_for_status()
                        view = WorkflowView.model_validate(response.json())
                        if view.state.status not in {"PENDING", "RUNNING", "VERIFYING"}:
                            break
                        time.sleep(0.2)
                    else:
                        client.post(path + "/cancel", headers=headers).raise_for_status()
                        raise RuntimeError("reliability_outer_timeout")
                    elapsed = (perf_counter() - started) * 1000
                    trace = client.get(path + "/trace", headers=headers).json()
                    client.post("/api/v1/auth/logout", headers=headers).raise_for_status()
                success = view.state.status == "AWAITING_REVIEW" and view.review_packet is not None
                expected_errors = {
                    "missing_notes": "missing_notes",
                    "missing_structured_history": "missing_structured_history",
                    "a2a_outage": "a2a_unavailable",
                    "llm_outage": "llm_unavailable",
                }
                expected = (
                    success
                    if scenario in {"healthy", "a2a_recovery", "missing_labs"}
                    else (
                        not success
                        and view.review is None
                        and view.review_packet is None
                        and view.state.error_code == expected_errors[scenario]
                    )
                )
                if scenario == "missing_labs":
                    expected = bool(
                        expected
                        and view.review_packet
                        and "no_imported_records:observation_count"
                        in view.review_packet.clinical_context.missing_information
                    )
                if scenario == "a2a_outage":
                    outage_observed = bool(expected)
                if backend.store.snapshot(target).fingerprint != before:
                    raise RuntimeError("benchmark_sources_changed")
                receipt = {
                    "state": view.state.model_dump(mode="json"),
                    "trace": trace,
                    "verification": view.verification.model_dump(mode="json")
                    if view.verification
                    else None,
                }
                (scenario_dir / "execution.json").write_text(
                    json.dumps(receipt, indent=2), encoding="utf-8"
                )
                rows.append(
                    Observation(
                        experiment=6,
                        arm="full_workflow",
                        case_id=scenario,
                        repeat=repeat,
                        status="run",
                        reason=view.state.error_code,
                        metrics={
                            "workflow_completion_rate": float(success),
                            "expected_outcome_rate": float(expected),
                            "latency_ms": elapsed,
                            "tool_execution_count": float(view.state.tool_calls),
                            "agent_failure_rate": float(
                                view.state.error_code
                                in {
                                    "a2a_unavailable",
                                    "a2a_timeout",
                                    "agent_unavailable",
                                    "agent_result_scope_violation",
                                }
                            ),
                            "missing_modality_handled": float(expected)
                            if scenario in {"missing_notes", "missing_structured_history"}
                            else None,
                            "service_recovery_success": float(success and outage_observed)
                            if scenario == "a2a_recovery"
                            else None,
                        },
                        counts={
                            "tool_executions": view.state.tool_calls,
                            "agent_started": sum(t["event"] == "agent_started" for t in trace),
                            "agent_finished": sum(t["event"] == "agent_finished" for t in trace),
                            "steps": view.state.steps_used,
                        },
                        trace_sha256=digest(trace),
                        execution_sha256=digest(receipt),
                    )
                )
        except Exception as exc:
            failure = {"error_type": type(exc).__name__, "stage": "isolated_workflow_runtime"}
            safe_codes = {
                "backend_port_in_use",
                "evidence_port_in_use",
                "backend_startup_failed",
                "evidence_startup_failed",
                "backend_startup_timeout",
                "evidence_startup_timeout",
                "reliability_outer_timeout",
                "benchmark_sources_changed",
            }
            if isinstance(exc, RuntimeError) and str(exc) in safe_codes:
                failure["error_code"] = str(exc)
            (scenario_dir / "failure.json").write_text(json.dumps(failure), encoding="utf-8")
            rows.append(
                Observation(
                    experiment=6,
                    arm="full_workflow",
                    case_id=scenario,
                    repeat=repeat,
                    status="failed",
                    reason=failure.get("error_code", "workflow_runtime_failure"),
                    metrics={"failure_latency_ms": (perf_counter() - scenario_started) * 1000},
                    execution_sha256=digest(failure),
                )
            )
        finally:
            if reserved is not None:
                reserved.close()
        (directory / "observations.json").write_text(
            json.dumps([r.model_dump(mode="json") for r in rows], indent=2), encoding="utf-8"
        )
    return rows


def prepare_missing(backend: ResearchBackend, scenario: str, repeat: int) -> UUID:
    """Committed-source-derived synthetic variants, imported by actual FHIR service."""
    from mage_med_backend.demo import CASE
    from mage_med_backend.importing import ClinicalTextService, FhirImportService
    from mage_med_contracts import SourceFormat

    if scenario not in {"missing_notes", "missing_structured_history", "missing_labs"}:
        raise ValueError("invalid_missing_data_scenario")
    bundle = json.loads((CASE / "patient_bundle.json").read_bytes())
    resources = (
        {"Patient", "Encounter"}
        if scenario == "missing_structured_history"
        else {
            "Patient",
            "Encounter",
            "Condition",
            "Observation",
            "MedicationRequest",
            "AllergyIntolerance",
        }
    )
    if scenario == "missing_labs":
        resources.discard("Observation")
    bundle["entry"] = [e for e in bundle["entry"] if e["resource"]["resourceType"] in resources]
    # Patient identity/encounter are linkage metadata, not a usable clinical history.
    if scenario == "missing_structured_history":
        bundle["entry"] = [e for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient"]
        # Leave the patient with no usable sources: the real harness should abstain.
    report = FhirImportService(backend.engine, max_bytes=1024 * 1024).import_bytes(
        json.dumps(bundle).encode(),
        original_filename="synthetic-missing-modality.json",
        source_locator="synthetic://research/missing/" + scenario,
        dataset_id=f"research-{scenario}-{repeat}",
        dataset_version="1.0.0",
        synthetic_seed=backend.settings.seed,
    )
    patient = next(e.normalized_id for e in report.resources if e.resource_type == "Patient")
    assert patient is not None
    if scenario in {"missing_structured_history", "missing_labs"}:
        note = {
            "notes": [
                {
                    "id": "research-note-only",
                    "patient_id": str(patient),
                    "note_type": "clinical_history",
                    "authored_at": "2026-01-15T09:00:00Z",
                    "text": (
                        "SYNTHETIC SOFTWARE TEST. "
                        + (
                            "Structured laboratory observations are intentionally absent."
                            if scenario == "missing_labs"
                            else "Structured clinical history is intentionally absent."
                        )
                    ),
                }
            ]
        }
        ClinicalTextService(
            backend.engine,
            max_upload_bytes=1024 * 1024,
            max_note_bytes=262144,
            max_notes=10,
            chunk_characters=1000,
            chunk_overlap=100,
        ).import_bytes(
            json.dumps(note).encode(),
            source_format=SourceFormat.JSON,
            original_filename="synthetic-note-only.json",
            source_locator="synthetic://research/missing/notes-only",
            dataset_id=(
                f"research-notes-only-{repeat}"
                if scenario == "missing_structured_history"
                else f"research-missing-labs-note-{repeat}"
            ),
            dataset_version="1.0.0",
            synthetic=True,
            synthetic_seed=backend.settings.seed,
        )
    return patient
