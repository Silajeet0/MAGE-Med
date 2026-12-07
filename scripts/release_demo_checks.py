"""Additional real R9 observations for the existing isolated Chrome demonstration."""

import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from httpx2 import Client
from mage_med_backend.operations.mlflow import local_client


def save(path: Path, body: object) -> None:
    path.write_text(json.dumps(body, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def observe(
    directory: Path,
    client: Client,
    headers: dict[str, str],
    patient: str,
    run: str,
    name: str,
    view: dict[str, Any],
) -> dict[str, Any]:
    path = f"/api/v1/patients/{patient}/runs/{run}"
    trace_response = client.get(path + "/trace", headers=headers)
    trace_response.raise_for_status()
    trace = trace_response.json()
    deadline = time.monotonic() + 180
    while True:
        response = client.get(path + "/lineage", headers=headers)
        response.raise_for_status()
        lineage = response.json()
        if lineage.get("tracking_status") != "pending":
            break
        if time.monotonic() > deadline:
            raise TimeoutError("release_tracking_deadline")
        time.sleep(0.5)
    if lineage.get("tracking_status") != "recorded":
        raise RuntimeError("release_tracking_not_recorded")
    tracker = local_client(directory / "mlflow.db", directory / "mlflow-artifacts")
    readback = {
        phase: tracker.get_run(key).info.status for phase, key in lineage["mlflow_runs"].items()
    }
    if not readback or any(v != "FINISHED" for v in readback.values()):
        raise RuntimeError("release_mlflow_readback_failed")
    packet = view["review_packet"]
    if packet is None or packet["verification"]["reference_integrity"] != "passed":
        raise RuntimeError("release_packet_not_source_verified")
    evidence = packet["evidence_package"]
    patients = packet["evidence"]
    references = evidence["external_reference_evidence"]
    if (
        not references
        or not any(e.get("structured_fact") for e in patients)
        or not any(e.get("content") for e in patients)
    ):
        raise RuntimeError("release_evidence_tier_or_modality_missing")
    if not any(e.get("graph_relationships") for e in patients) or not any(
        e.get("graph_paths") for e in references
    ):
        raise RuntimeError("release_actual_graph_contribution_missing")
    if len({t["trace_id"] for t in trace}) != 1:
        raise RuntimeError("release_trace_correlation_failed")
    calls = sum(t["event"] == "mcp_server_call" for t in trace)
    tasks = {t.get("a2a_task_id") for t in trace if t.get("a2a_task_id")}
    if calls != 6 or not tasks or not any(t["event"] == "a2a_completed" for t in trace):
        raise RuntimeError("release_real_protocol_evidence_missing")
    receipt = {
        "synthetic": True,
        "test_doubles": False,
        "view": view,
        "trace": trace,
        "lineage": lineage,
        "mlflow_readback": readback,
    }
    save(directory / f"{name}-integration.json", receipt)
    return {
        "status": "passed",
        "workflow_state": view["state"]["status"],
        "workflow_id": run,
        "mcp_server_calls": calls,
        "a2a_tasks": len(tasks),
        "patient_items": len(patients),
        "reference_chunks": len(references),
        "reference_paths": sum(len(e.get("graph_paths", [])) for e in references),
        "mlflow_runs": lineage["mlflow_runs"],
        "missing_information": len(packet["missing_information"]),
    }


def check(
    directory: Path,
    client: Client,
    headers: dict[str, str],
    patient: str,
    main_run: str,
    main_view: dict[str, Any],
    as_of: str,
    password: str,
    foreign_patient: str,
) -> dict[str, Any]:
    main = observe(directory, client, headers, patient, main_run, "release-main", main_view)
    path = f"/api/v1/patients/{patient}/runs"
    started = time.monotonic()
    created = client.post(
        path,
        headers=headers,
        json={
            "workflow_name": "clinical_intelligence_reference",
            "clinician_question": (
                "Summarize missing ketone measurements and conflicting HbA1c observations "
                "with source limitations. Do not infer a ketone result."
            ),
            "as_of": as_of,
            "idempotency_key": str(uuid4()),
            "reference_options": {
                "corpus_id": "medlineplus-diabetes",
                "corpus_version": "1.0.0",
                "mode": "hybrid",
            },
        },
    )
    created.raise_for_status()
    run = created.json()["context"]["workflow_id"]
    client.post(path + "/" + run + "/start", headers=headers).raise_for_status()
    deadline = time.monotonic() + 650
    while time.monotonic() < deadline:
        response = client.get(path + "/" + run, headers=headers)
        response.raise_for_status()
        view = response.json()
        if view["state"]["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
            break
        time.sleep(0.5)
    else:
        client.post(path + "/" + run + "/cancel", headers=headers)
        raise TimeoutError("release_incomplete_case_deadline")
    save(directory / "case-a-result.json", {"synthetic": True, "view": view})
    if (
        view["state"]["status"] != "AWAITING_REVIEW"
        or not view["review_packet"]["missing_information"]
    ):
        raise RuntimeError("release_incomplete_case_not_review_ready_with_missingness")
    case_a = observe(directory, client, headers, patient, run, "case-a", view)
    case_a.update(
        latency_seconds=time.monotonic() - started,
        interpretation="source_checked_pending_human_review_not_clinically_adjudicated",
    )
    before = client.get(path, headers=headers).json()["items"]
    login = client.post(
        "/api/v1/auth/login", json={"username": "browser-restricted", "password": password}
    )
    login.raise_for_status()
    denied_headers = {
        "Authorization": "Bearer " + login.json()["access_token"],
        "X-Patient-Scope": foreign_patient,
    }
    denied = client.get(f"/api/v1/patients/{foreign_patient}/timeline", headers=denied_headers)
    client.post("/api/v1/auth/logout", headers=denied_headers).raise_for_status()
    after = client.get(path, headers=headers).json()["items"]
    case_b = {
        "synthetic": True,
        "operation": "cross_patient_timeline_read",
        "http_status": denied.status_code,
        "workflow_count_unchanged": len(before) == len(after),
    }
    save(directory / "case-b-result.json", case_b)
    if denied.status_code != 403 or len(before) != len(after):
        raise RuntimeError("release_scope_denial_failed")
    result = {
        "status": "passed",
        "main": main,
        "case_a": case_a,
        "case_b": case_b,
        "dependence": "two_questions_share_one_fictional_chart_not_independent_patients",
    }
    save(directory / "release-checks.json", result)
    return result
