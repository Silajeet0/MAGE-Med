"""Real synthetic demo. Starts only owned backend/A2A workers; never downloads models."""

import argparse
import asyncio
import json
import os
import secrets
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from httpx2 import Client
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.demo import (
    CASE as CASE,
)
from mage_med_backend.demo import (
    ROOT,
    load_case,
    port,
    prepare,
    worker,
)
from mage_med_backend.demo import (
    import_sources as import_sources,
)
from mage_med_backend.demo import (
    stop as stop,
)
from mage_med_backend.generation import create_llm_provider
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts.harness import WorkflowView


def run(
    directory: Path, manifest: dict[str, Any], settings: Settings, report: dict[str, Any]
) -> None:
    report["stage"] = "llm_availability"
    llm = asyncio.run(create_llm_provider(settings).availability())
    report["llm_availability"] = llm.model_dump(mode="json")
    if llm.status != "available":
        raise RuntimeError("llm_unavailable")
    report["stage"] = "source_import_and_projections"
    report["preparation"] = prepare(settings, manifest)
    backend_port, a2a_port = port(), port()
    while a2a_port == backend_port:
        a2a_port = port()
    base = f"http://127.0.0.1:{backend_port}"
    a2a = f"http://127.0.0.1:{a2a_port}"
    token, mcp_key, a2a_key = (secrets.token_urlsafe(48) for _ in range(3))
    from mage_med_backend.auth import AuthService

    account_password = secrets.token_urlsafe(48)
    account_engine = create_sqlite_engine(settings.database_url)
    try:
        AuthService(account_engine).create_user(
            "demo-runner", account_password, "Clinician", [UUID(manifest["patient_id"])]
        )
    finally:
        account_engine.dispose()

    env = {
        **os.environ,
        "MAGE_MED_DATABASE_URL": settings.database_url,
        "MAGE_MED_EMBEDDING_INDEX_ROOT": str(settings.embedding_index_root.resolve()),
        "MAGE_MED_EMBEDDING_CACHE_ROOT": str(settings.embedding_cache_root.resolve()),
        "MAGE_MED_HARNESS_API_TOKEN": token,
        "MAGE_MED_HARNESS_ACTOR_ROLE": "research_reviewer",
        "MAGE_MED_HARNESS_ALLOWED_PATIENT_IDS": json.dumps([manifest["patient_id"]]),
        "MAGE_MED_MCP_SIGNING_KEY": mcp_key,
        "MAGE_MED_MCP_ENDPOINT": base + "/mcp",
        "MAGE_MED_MCP_TIMEOUT_SECONDS": "120",
        "MAGE_MED_A2A_SIGNING_KEY": a2a_key,
        "MAGE_MED_A2A_ENDPOINT": a2a,
        "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
    }
    # The independent Evidence worker receives no API/MCP secrets or clinical-store path.
    evidence_env = {
        key: value for key, value in os.environ.items() if not key.startswith("MAGE_MED_")
    }
    evidence_env.update(
        MAGE_MED_A2A_SIGNING_KEY=a2a_key,
        MAGE_MED_A2A_ENDPOINT=a2a,
        MAGE_MED_A2A_TIMEOUT_SECONDS="180",
    )
    report["stage"] = "protocol_workers"
    with ExitStack() as stack:
        worker(
            stack,
            directory,
            "a2a",
            ["-m", "mage_med_a2a_evidence_agent.main"],
            evidence_env,
            a2a + "/.well-known/agent-card.json",
        )
        worker(
            stack,
            directory,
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
            env,
            base + "/api/v1/health/live",
        )
        with Client(base_url=base, trust_env=False, timeout=10) as login_client:
            login = login_client.post(
                "/api/v1/auth/login", json={"username": "demo-runner", "password": account_password}
            )
            login.raise_for_status()
            token = login.json()["access_token"]
        headers = {"Authorization": "Bearer " + token, "X-Patient-Scope": manifest["patient_id"]}
        with Client(base_url=base, headers=headers, trust_env=False, timeout=10) as client:
            path = f"/api/v1/patients/{manifest['patient_id']}/workflows"
            report["stage"] = "workflow_execution"
            created = client.post(
                path,
                json={
                    "workflow_name": "clinical_intelligence",
                    "clinician_question": manifest["question"],
                    "idempotency_key": str(uuid4()),
                    "as_of": manifest["as_of"],
                },
            )
            created.raise_for_status()
            path += "/" + created.json()["context"]["workflow_id"]
            report["workflow_id"] = created.json()["context"]["workflow_id"]
            client.post(path + "/start").raise_for_status()
            deadline = time.monotonic() + settings.clinical_workflow_timeout_seconds + 15
            while time.monotonic() < deadline:
                response = client.get(path + "/status")
                response.raise_for_status()
                state = response.json()
                if state["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
                    break
                time.sleep(1)
            else:
                client.post(path + "/cancel").raise_for_status()
                raise RuntimeError("demo_poll_timeout")
            result = client.get(path + "/result")
            result.raise_for_status()
            view = WorkflowView.model_validate(result.json())
            trace_response = client.get(path + "/trace")
            trace_response.raise_for_status()
            trace = trace_response.json()
            (directory / "result.json").write_text(view.model_dump_json(indent=2) + "\n")
            (directory / "trace.json").write_text(json.dumps(trace, indent=2) + "\n")
            report.update(
                state=view.state.status,
                error_code=view.state.error_code,
                trace_events=len(trace),
                trace_id=str(view.state.context.trace_id),
            )
            packet = view.review_packet
            if view.state.status != "AWAITING_REVIEW" or packet is None:
                raise RuntimeError(view.state.error_code or "demo_no_review_packet")
            warnings = {issue.code for issue in packet.verification_warnings}
            if not set(manifest["expected_warning_codes"]) <= warnings:
                raise RuntimeError("demo_conflict_warnings_missing")
            if not packet.missing_information or not packet.human_review_claim_ids:
                raise RuntimeError("demo_uncertainty_missing")
            if not any(e.graph_relationships for e in packet.evidence) or not any(
                "vector" in e.retrieval_methods for e in packet.evidence
            ):
                raise RuntimeError("demo_graphrag_incomplete")
            if not any(e.content for e in packet.evidence) or not any(
                e.structured_fact for e in packet.evidence
            ):
                raise RuntimeError("demo_modality_missing")
            events = {event["event"] for event in trace}
            if not {"mcp_server_call", "a2a_completed", "agent_finished"} <= events:
                raise RuntimeError("demo_protocol_trace_incomplete")
            engine = create_sqlite_engine(settings.database_url)
            try:
                unchanged = (
                    RetrievalStore(engine).snapshot(UUID(manifest["patient_id"])).fingerprint
                    == (report["preparation"]["source_fingerprint"])
                )
            finally:
                engine.dispose()
            if not unchanged:
                raise RuntimeError("demo_sources_changed")
            report.update(
                status="run",
                stage="complete",
                warning_codes=sorted(warnings),
                sources_unchanged=True,
                model=packet.generation.model_info.model_dump(mode="json"),
                metrics=packet.generation.metrics.model_dump(mode="json"),
                review_status=packet.review_status,
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    directory = (args.output_dir or ROOT / "var/demo-runs" / str(uuid4())).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report: dict[str, Any] = {
        "status": "blocked",
        "synthetic": True,
        "test_doubles": False,
        "stage": "setup",
    }
    try:
        manifest = load_case()
        report["case_id"] = manifest["case_id"]
        settings = Settings(
            database_url=f"sqlite:///{directory / 'demo.sqlite'}",
            embedding_index_root=directory / "indexes",
        )
        run(directory, manifest, settings, report)
    except Exception as exc:
        # Keep raw exception messages (which may contain secrets/content) out of reports.
        report.update(
            status="failed" if "workflow_id" in report else "blocked",
            failure_type=type(exc).__name__,
        )
        if isinstance(exc, RuntimeError) and str(exc).replace("_", "").isalnum():
            report["error_code"] = str(exc)
    (directory / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "status": report["status"],
                "state": report.get("state"),
                "error_code": report.get("error_code"),
                "report": str(directory / "report.json"),
            }
        )
    )
    return 0 if report["status"] == "run" else 1


if __name__ == "__main__":
    raise SystemExit(main())
