"""Real synthetic demo. Starts only owned backend/A2A workers; never downloads models."""

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from httpx2 import Client, HTTPError
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.generation import create_llm_provider
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import ClinicalTextService, FhirImportService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts import SourceFormat
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_contracts.harness import WorkflowView
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "data/synthetic/clinical_demo/v1"


def load_case():
    manifest = json.loads((CASE / "manifest.json").read_bytes())
    if manifest["synthetic"] is not True or manifest["contains_real_patient_data"] is not False:
        raise ValueError("demo_requires_synthetic_manifest")
    for item in manifest["files"]:
        path = (CASE / item["path"]).resolve()
        if (
            not path.is_relative_to(CASE)
            or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]
        ):
            raise ValueError("demo_fixture_checksum_mismatch")
    return manifest


def import_sources(engine, settings, manifest):
    """Import the committed two-modality case with real parsers and replay checks."""
    fhir = FhirImportService(engine, max_bytes=settings.fhir_max_upload_bytes)
    text = ClinicalTextService(
        engine,
        max_upload_bytes=settings.clinical_text_max_upload_bytes,
        max_note_bytes=settings.clinical_text_max_note_bytes,
        max_notes=settings.clinical_text_max_notes,
        chunk_characters=settings.clinical_text_chunk_characters,
        chunk_overlap=settings.clinical_text_chunk_overlap,
    )
    replays = []
    for _ in range(2):
        fhir_report = fhir.import_bytes(
            (CASE / "patient_bundle.json").read_bytes(),
            original_filename="patient_bundle.json",
            source_locator="synthetic://clinical_demo/v1/patient_bundle.json",
            dataset_id=manifest["fhir_dataset_id"],
            dataset_version="1.0.0",
            synthetic_seed=manifest["seed"],
        )
        text_report = text.import_bytes(
            (CASE / "notes.json").read_bytes(),
            source_format=SourceFormat.JSON,
            original_filename="notes.json",
            source_locator="synthetic://clinical_demo/v1/notes.json",
            dataset_id=manifest["text_dataset_id"],
            dataset_version="1.0.0",
            synthetic=True,
            synthetic_seed=manifest["seed"],
        )
        replays.append(fhir_report.idempotent_replay and text_report.idempotent_replay)
    if replays != [False, True]:
        raise ValueError("demo_import_replay_failed")


def prepare(settings, manifest):
    """Migrate isolated SQLite, import twice to prove replay, and build real projections."""
    config = Config(str(ROOT / "apps/backend/alembic.ini"))
    config.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(settings.database_url)
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=settings.neo4j_timeout_seconds,
    )
    try:
        import_sources(engine, settings, manifest)
        patient = UUID(manifest["patient_id"])
        scope = EmbeddingScope(kind="patient", patient_id=patient)
        # Cached weights only. No fixture vectors or fallback embedding provider.
        index = EmbeddingService(
            engine, create_embedding_provider(settings), settings.embedding_index_root
        ).build(scope)
        graph = GraphSyncService(
            engine, Neo4jGraphRepository(driver, database=settings.neo4j_database)
        ).synchronize(patient_id=patient)
        return {
            "idempotent_import_replay": True,
            "index": index.model_dump(mode="json"),
            "graph": graph.model_dump(mode="json"),
            "source_fingerprint": RetrievalStore(engine).snapshot(patient).fingerprint,
        }
    finally:
        driver.close()
        engine.dispose()


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def worker(stack, directory, name, args, env, ready_url):
    log = stack.enter_context((directory / f"{name}.log").open("wb"))
    process = subprocess.Popen(
        [sys.executable, *args], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT
    )
    stack.callback(stop, process)
    with Client(trust_env=False, timeout=1) as client:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"{name}_startup_failed")
            try:
                if client.get(ready_url).status_code == 200:
                    return
            except HTTPError:
                pass
            time.sleep(0.1)
    raise RuntimeError(f"{name}_startup_timeout")


def run(directory, manifest, settings, report):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    directory = (args.output_dir or ROOT / "var/demo-runs" / str(uuid4())).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    report = {"status": "blocked", "synthetic": True, "test_doubles": False, "stage": "setup"}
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
