"""Bounded genuine workflow/browser validation of an already imported synthetic cohort."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import time
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from httpx2 import Client, HTTPError
from mage_med_backend.auth import AuthService
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.demo import port, stop, worker
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.operations.mlflow import local_client
from mage_med_backend.persistence import ConditionRecord
from mage_med_backend.persistence.models import ReferenceChunkRecord, ReferenceDocumentRecord
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.service import ReferenceCorpusService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_knowledge_graph import create_neo4j_driver
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from sqlalchemy import select
from sqlalchemy.orm import Session

from scripts.ingest_synthea import ROOT, _output_path, write_json
from scripts.release_demo_checks import observe
from scripts.start_local import environment, frontend_environment


def run(
    manifest: Path,
    directory: Path,
    report: dict[str, Any],
    browser: bool,
    reference_question: str,
    reference_only: bool,
    inspect_workflow: str | None,
    tracking_dir: Path | None,
) -> None:
    imported = json.loads(manifest.read_bytes())
    if imported["dry_run"] or imported["status"] != "passed" or imported["selected_patients"] != 10:
        raise ValueError("requires_successful_ten_patient_import")
    cohort = Path(imported["output_dir"]).parents[1]
    settings = Settings(
        database_url=f"sqlite:///{(cohort / 'cohort.sqlite').as_posix()}",
        embedding_index_root=cohort / "indexes",
    )
    engine = create_sqlite_engine(settings.database_url)
    ids = [r["patient_id"] for r in imported["results"]]
    with Session(engine) as session:
        conditions = session.scalars(
            select(ConditionRecord).where(ConditionRecord.patient_id.in_(ids))
        )
        diabetes = {c.patient_id for c in conditions if "diabet" in json.dumps(c.code).casefold()}
    sizes = {
        r["patient_id"]: sum(r["record_counts"].get(k, 0) for k in ("imported", "updated"))
        + r.get("note_chunks", 0)
        for r in imported["results"]
    }
    selected = sorted(ids, key=lambda i: (i not in diabetes, sizes[i], i))[:2]
    report["selection"] = "two_smallest_source_counts_prioritizing_source_diabetes_labels"
    report["patients"] = selected
    report["stage"] = "reference_preparation"
    embeddings = EmbeddingService(
        engine, create_embedding_provider(settings), settings.embedding_index_root
    )
    corpus = ReferenceCorpusService(engine, embeddings)
    report["reference_import"] = corpus.import_package(
        ROOT / "data/reference/medlineplus-diabetes/1.0.0/manifest.json"
    ).model_dump(mode="json")
    ref_index = embeddings.build(
        EmbeddingScope(kind="reference", corpus_id="medlineplus-diabetes", corpus_version="1.0.0")
    )
    report["reference_index"] = {
        "vectors": ref_index.manifest.vector_count,
        "index_id": str(ref_index.manifest.index_id),
    }
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    try:
        graph = ReferenceGraphService(
            corpus, ReferenceGraphRepository(driver, database=settings.neo4j_database)
        )
        report["reference_graph"] = graph.synchronize_reference(
            "medlineplus-diabetes", "1.0.0", patient_id=UUID(selected[0])
        ).model_dump(mode="json")
        with driver.session(database=settings.neo4j_database) as session:
            report["graph_node_counts"] = [
                dict(r)
                for r in session.run(
                    "MATCH (n) RETURN labels(n) AS labels, count(n) AS count ORDER BY labels"
                )
            ]
            report["graph_relationship_counts"] = [
                dict(r)
                for r in session.run(
                    "MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS count ORDER BY type"
                )
            ]
    finally:
        driver.close()
    # A larger bounded scan is configuration, not a relaxed authorization or workflow budget.
    sources = RetrievalStore(engine, max_records=10000)
    fingerprints = {p: sources.snapshot(UUID(p)).fingerprint for p in selected}
    password = secrets.token_urlsafe(48)
    username = "dataset-" + uuid4().hex[:12]
    operator = AuthService(engine).create_user(
        username, password, "Clinician", [UUID(i) for i in selected]
    )
    AuthService(engine).create_user(
        username + "-restricted", password, "Clinician", [UUID(selected[0])]
    )
    api, a2a, ui = port(), port(), port()
    base = f"http://127.0.0.1:{api}"
    backend, evidence = environment(settings, api, a2a)
    evidence["MAGE_MED_A2A_TIMEOUT_SECONDS"] = "180"
    tracking = tracking_dir.resolve() if tracking_dir else directory
    backend.update(
        {
            "MAGE_MED_DATABASE_URL": settings.database_url,
            "MAGE_MED_EMBEDDING_INDEX_ROOT": str(settings.embedding_index_root.resolve()),
            "MAGE_MED_RUNTIME_MLFLOW_DATABASE": str(tracking / "mlflow.db"),
            "MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS": str(tracking / "mlflow-artifacts"),
            "MAGE_MED_NEO4J_URI": settings.neo4j_uri,
            "MAGE_MED_RETRIEVAL_MAX_RECORDS": "10000",
            "MAGE_MED_MCP_TIMEOUT_SECONDS": "180",
            "MAGE_MED_A2A_TIMEOUT_SECONDS": "180",
        }
    )
    report["stage"] = "real_protocol_workers"
    try:
        with ExitStack() as stack:
            worker(
                stack,
                directory,
                "evidence",
                ["-m", "mage_med_a2a_evidence_agent.main"],
                evidence,
                f"http://127.0.0.1:{a2a}/.well-known/agent-card.json",
                startup_timeout_seconds=120,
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
                    str(api),
                    "--no-access-log",
                ],
                backend,
                base + "/api/v1/health/live",
                startup_timeout_seconds=120,
            )
            report["stage"] = "workflow_execution"
            if browser:
                log = stack.enter_context((directory / "vite.log").open("wb"))
                frontend = subprocess.Popen(
                    [
                        "node",
                        str(ROOT / "node_modules/vite/bin/vite.js"),
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(ui),
                        "--strictPort",
                    ],
                    cwd=ROOT / "apps/frontend",
                    env=frontend_environment(api),
                    stdout=log,
                    stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                stack.callback(stop, frontend)
                startup_deadline = time.monotonic() + 120
                with Client(trust_env=False, timeout=2) as probe:
                    while True:
                        if frontend.poll() is not None:
                            raise RuntimeError("dataset_frontend_startup_failed")
                        try:
                            if probe.get(f"http://127.0.0.1:{ui}").status_code == 200:
                                break
                        except HTTPError:
                            pass
                        if time.monotonic() > startup_deadline:
                            raise TimeoutError("dataset_frontend_startup_deadline")
                        time.sleep(0.2)
                result = subprocess.run(
                    ["node", str(ROOT / "scripts/dashboard_browser_smoke.mjs")],
                    input=json.dumps(
                        {
                            "url": f"http://127.0.0.1:{ui}",
                            "username": username,
                            "password": password,
                            "patient": selected[0],
                            "reference": True,
                            "question": reference_question,
                            "readinessOnly": True,
                            "existingWorkflowId": inspect_workflow,
                            "graphTimeoutMs": 180000,
                            "directory": str(directory),
                            "debugPort": port(),
                            "chrome": os.environ.get("MAGE_MED_CHROME_BIN"),
                        }
                    ),
                    text=True,
                    capture_output=True,
                    timeout=850,
                )
                report["browser"] = json.loads(result.stdout.strip().splitlines()[-1])
            with Client(base_url=base, trust_env=False, timeout=180) as client:
                login = client.post(
                    "/api/v1/auth/login", json={"username": username, "password": password}
                )
                login.raise_for_status()
                token = login.json()["access_token"]
                restricted = client.post(
                    "/api/v1/auth/login",
                    json={
                        "username": username + "-restricted",
                        "password": password,
                    },
                )
                restricted.raise_for_status()
                restricted_headers = {
                    "Authorization": "Bearer " + restricted.json()["access_token"]
                }
                denied = client.get(
                    f"/api/v1/patients/{selected[1]}/timeline",
                    headers={
                        **restricted_headers,
                        "X-Patient-Scope": selected[1],
                    },
                )
                listed = client.get("/api/v1/patients", headers=restricted_headers)
                listed.raise_for_status()
                report["scope_checks"] = {
                    "cross_patient_http": denied.status_code,
                    "unauthenticated_http": client.get("/api/v1/patients").status_code,
                    "listed_patients": [p["patient_id"] for p in listed.json()["items"]],
                }
                if (
                    denied.status_code != 403
                    or report["scope_checks"]["unauthenticated_http"] != 401
                    or report["scope_checks"]["listed_patients"] != [selected[0]]
                ):
                    raise RuntimeError("patient_scope_validation_failed")
                client.post("/api/v1/auth/logout", headers=restricted_headers).raise_for_status()
                if inspect_workflow:
                    response = client.get(
                        f"/api/v1/patients/{selected[0]}/runs/{inspect_workflow}",
                        headers={
                            "Authorization": "Bearer " + token,
                            "X-Patient-Scope": selected[0],
                        },
                    )
                    response.raise_for_status()
                    report["inspected_workflow"] = inspect_workflow
                    report["inspected_state"] = response.json()["state"]["status"]
                    report["new_workflows_created"] = 0
                    report["status"] = report["browser"]["status"]
                    client.post(
                        "/api/v1/auth/logout", headers={"Authorization": "Bearer " + token}
                    ).raise_for_status()
                    return
                report["workflows"] = []
                report["expected_workflows"] = 1 if reference_only else 2
                for position, patient in enumerate(selected[:1] if reference_only else selected):
                    headers = {"Authorization": "Bearer " + token, "X-Patient-Scope": patient}
                    path = f"/api/v1/patients/{patient}/runs"
                    runs_response = client.get(path, headers=headers)
                    runs_response.raise_for_status()
                    runs = [
                        r
                        for r in runs_response.json()["items"]
                        if r["context"]["actor_id"] == str(operator.user_id)
                    ]
                    # Reuse the browser's reference workflow, including a failed attempt.
                    started = time.perf_counter()
                    if runs:
                        run_id = runs[0]["context"]["workflow_id"]
                        if runs[0]["status"] == "PENDING":
                            client.post(
                                path + "/" + run_id + "/start", headers=headers
                            ).raise_for_status()
                    else:
                        body: dict[str, Any] = {
                            "workflow_name": "clinical_intelligence_reference"
                            if position == 0
                            else "clinical_intelligence",
                            "clinician_question": reference_question
                            if position == 0
                            else "Summarize source-linked history and missing information.",
                            "as_of": "2026-12-08T23:59:59+05:30",
                            "idempotency_key": str(uuid4()),
                        }
                        if position == 0:
                            body["reference_options"] = {
                                "corpus_id": "medlineplus-diabetes",
                                "corpus_version": "1.0.0",
                                "mode": "hybrid",
                            }
                        response = client.post(path, headers=headers, json=body)
                        response.raise_for_status()
                        run_id = response.json()["context"]["workflow_id"]
                        client.post(
                            path + "/" + run_id + "/start", headers=headers
                        ).raise_for_status()
                    deadline = time.monotonic() + 650
                    while True:
                        response = client.get(path + "/" + run_id, headers=headers)
                        response.raise_for_status()
                        view = response.json()
                        if view["state"]["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
                            break
                        if time.monotonic() > deadline:
                            client.post(path + "/" + run_id + "/cancel", headers=headers)
                            raise TimeoutError("bounded_dataset_workflow_deadline")
                        time.sleep(0.5)
                    write_json(directory / f"workflow-{position}.json", view)
                    receipt = {
                        "patient_id": patient,
                        "workflow_id": run_id,
                        "state": view["state"]["status"],
                        "error_code": view["state"].get("error_code"),
                        "observation_seconds": time.perf_counter() - started,
                    }
                    report["workflows"].append(receipt)
                    trace_response = client.get(path + "/" + run_id + "/trace", headers=headers)
                    trace_response.raise_for_status()
                    trace = trace_response.json()
                    write_json(directory / f"trace-{position}.json", trace)
                    receipt["trace_events"] = len(trace)
                    receipt["mcp_server_calls"] = sum(
                        t["event"] == "mcp_server_call" for t in trace
                    )
                    receipt["a2a_tasks"] = len(
                        {t["a2a_task_id"] for t in trace if t.get("a2a_task_id")}
                    )
                    receipt["agents"] = sorted({t["agent"] for t in trace if t.get("agent")})
                    receipt["persisted_creation_to_terminal_seconds"] = (
                        datetime.fromisoformat(view["state"]["updated_at"])
                        - datetime.fromisoformat(view["state"]["created_at"])
                    ).total_seconds()
                    write_json(directory / "report.json", report)
                    if receipt["state"] != "AWAITING_REVIEW":
                        continue
                    if position == 0:
                        receipt.update(
                            observe(directory, client, headers, patient, run_id, "reference", view)
                        )
                    tracking_deadline = time.monotonic() + 180
                    while True:
                        lineage_response = client.get(
                            path + "/" + run_id + "/lineage", headers=headers
                        )
                        lineage_response.raise_for_status()
                        lineage = lineage_response.json()
                        if lineage.get("tracking_status") != "pending":
                            break
                        if time.monotonic() > tracking_deadline:
                            raise TimeoutError("dataset_tracking_deadline")
                        time.sleep(0.5)
                    tracker = local_client(directory / "mlflow.db", directory / "mlflow-artifacts")
                    readback = {
                        k: tracker.get_run(v).info.status for k, v in lineage["mlflow_runs"].items()
                    }
                    if (
                        lineage.get("tracking_status") != "recorded"
                        or not readback
                        or any(v != "FINISHED" for v in readback.values())
                    ):
                        raise RuntimeError("dataset_mlflow_readback_failed")
                    receipt["mlflow_runs"] = lineage["mlflow_runs"]
                    receipt["mlflow_readback"] = readback
                    resolved = 0
                    for item in view["review_packet"]["evidence"]:
                        if item["patient_id"] != patient:
                            raise ValueError("cross_patient_displayed_evidence")
                        for key in ("content_href", "provenance_href"):
                            client.get(item["source"][key], headers=headers).raise_for_status()
                            resolved += 1
                    with Session(engine) as db:
                        for ref in (view["review_packet"].get("evidence_package") or {}).get(
                            "external_reference_evidence", []
                        ):
                            chunk = db.get(ReferenceChunkRecord, ref["chunk_id"])
                            document = db.get(ReferenceDocumentRecord, ref["document_id"])
                            if chunk is None or document is None or chunk.text != ref["excerpt"]:
                                raise ValueError("unresolvable_reference_excerpt")
                            resolved += 1
                    receipt["resolved_source_links"] = resolved
                    receipt["generation"] = view["review_packet"]["generation"]
                    receipt["sources_unchanged"] = (
                        sources.snapshot(UUID(patient)).fingerprint == fingerprints[patient]
                    )
                client.post(
                    "/api/v1/auth/logout", headers={"Authorization": "Bearer " + token}
                ).raise_for_status()
    finally:
        engine.dispose()
    report["status"] = (
        "passed"
        if len(report["workflows"]) == report["expected_workflows"]
        and all(
            r["state"] == "AWAITING_REVIEW" and r.get("sources_unchanged")
            for r in report["workflows"]
        )
        and (not browser or report["browser"]["status"] == "passed")
        else "failed"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--reference-question", default="Summarize HbA1c with reference context.")
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--inspect-workflow", type=UUID)
    parser.add_argument("--tracking-dir", type=Path)
    args = parser.parse_args()
    directory = _output_path(args.output_dir, [ROOT / "data/raw"])
    directory.mkdir(parents=True, exist_ok=False)
    report: dict[str, Any] = {
        "status": "blocked",
        "synthetic": True,
        "test_doubles": False,
        "study": "external-dataset-integration-v1",
        "review": "no_action",
    }
    try:
        run(
            args.manifest,
            directory,
            report,
            args.browser,
            args.reference_question,
            args.reference_only,
            str(args.inspect_workflow) if args.inspect_workflow else None,
            args.tracking_dir,
        )
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="failed", failure_type=type(exc).__name__)
        if isinstance(exc, RuntimeError) and str(exc).replace("_", "").isalnum():
            report["failure_code"] = str(exc)
    write_json(directory / "report.json", report)
    print(json.dumps({"status": report["status"], "report": str(directory / "report.json")}))
    raise SystemExit(0 if report["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
