"""Real local MLflow, genuine MCP/A2A, explicit unit inference and privacy canaries."""

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from mage_med_agent_harness.state import HarnessError
from mage_med_backend.auth import AuthService
from mage_med_backend.operations.mlflow import local_client
from mage_med_backend.operations.projection import digest
from mage_med_contracts.harness import CreateWorkflowRequest, ToolName
from test_mcp_protocol import mcp_server as _protocol_fixture
from test_reference_workflow import setup_protocol

mcp_server = _protocol_fixture


@pytest.fixture(autouse=True)
def tracking_paths(monkeypatch, tmp_path):
    monkeypatch.setenv("MAGE_MED_RUNTIME_TRACKING_ENABLED", "true")
    monkeypatch.setenv("MAGE_MED_RUNTIME_MLFLOW_DATABASE", str(tmp_path / "tracking.db"))
    monkeypatch.setenv("MAGE_MED_RUNTIME_MLFLOW_ARTIFACTS", str(tmp_path / "mlflow-artifacts"))
    # SDK/schema startup is a separate prerequisite, not delivery latency. Cold
    # initialization exceeded the 45s delivery assertion on Windows and leaked
    # unfinished work into the next Alembic fixture. R8 records startup separately.
    local_client(tmp_path / "tracking.db", tmp_path / "mlflow-artifacts")


async def settled(ops, patient, workflow, expected="recorded"):
    async with asyncio.timeout(45):
        while True:
            view = ops.observation(patient, workflow)
            if view.tracking_status == expected:
                return view
            await asyncio.sleep(0.05)


@pytest.mark.anyio
async def test_actual_runtime_mlflow_protocol_lineage_delayed_review_and_canaries(
    mcp_server, tmp_path, caplog
):
    app, service, context, _, base = mcp_server
    patient = context.patient_id
    setup_protocol(app, service, patient, tmp_path)
    ops = app.state.operations_service
    canaries = [
        "CANARY_PATIENT_NAME_R6",
        "CANARY_SECRET_PASSWORD_R6",
        "CANARY_CLINICAL_QUESTION_R6",
        "CANARY_REVIEW_NOTE_R6",
    ]
    account = AuthService(service.engine).create_user(
        canaries[0], canaries[1], "Clinician", [patient]
    )
    note = next(e.content for e in service.sources.snapshot(patient).evidence.values() if e.content)
    async with AsyncClient(base_url=base, trust_env=False, timeout=120) as client:
        login = await client.post(
            "/api/v1/auth/login", json={"username": canaries[0], "password": canaries[1]}
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {
            "Authorization": "Bearer " + token,
            "X-Patient-Scope": str(patient),
            "X-Request-ID": canaries[0],
        }
        created = await client.post(
            f"/api/v1/patients/{patient}/runs",
            headers=headers,
            json={
                "workflow_name": "clinical_intelligence_reference",
                "clinician_question": "HbA1c " + canaries[2],
                "idempotency_key": str(uuid4()),
                "as_of": "2026-12-03T00:00:00Z",
                "reference_options": {
                    "corpus_id": "medlineplus-diabetes",
                    "corpus_version": "1.0.0",
                    "mode": "vector_only",
                },
            },
        )
        assert created.status_code == 200, created.text
        state = created.json()
        workflow = __import__("uuid").UUID(state["context"]["workflow_id"])
        request_id = created.headers["X-Execution-Request-ID"]
        executed = await client.post(
            f"/api/v1/patients/{patient}/runs/{workflow}/execute", headers=headers
        )
        assert executed.status_code == 200 and executed.json()["status"] == "AWAITING_REVIEW", (
            executed.text
        )
        observation = await settled(ops, patient, workflow)
        assert observation.parameters["reference_version"] == "1.0.0"
        assert observation.parameters["prompt_version"] == "clinical-reference-synthesis-1.1.0"
        assert any(
            str(s.span_id) == request_id and s.request_sha256 == digest(canaries[0])
            for s in observation.spans
        )
        stages = {s.stage for s in observation.spans}
        assert {"api", "agent", "mcp", "a2a", "generation", "verification", "retrieval"} <= stages
        assert observation.metrics["mcp_calls"] == 6 and observation.metrics["a2a_tasks"] == 1
        assert len({s.mcp_call_id for s in observation.spans if s.mcp_call_id}) == 6
        assert len({s.a2a_message_id for s in observation.spans if s.a2a_message_id}) == 2
        assert all(
            s.parent_id is None or any(p.span_id == s.parent_id for p in observation.spans)
            for s in observation.spans
        )
        execution_end = next(s.ended_at for s in observation.spans if s.stage == "execution")
        ml = local_client(
            ops.settings.runtime_mlflow_database, ops.settings.runtime_mlflow_artifacts
        )
        first = ml.get_run(observation.mlflow_runs["execution"])
        assert first.info.status == "FINISHED" and first.data.tags["review_state"] == "pending"
        view = service.store.view(patient, workflow)
        # Genuine authenticated backend decision, explicitly a synthetic software test.
        decision = await client.post(
            f"/api/v1/patients/{patient}/runs/{workflow}/review",
            headers=headers,
            json={
                "review_id": str(view.review.review_id),
                "decision": "APPROVE",
                "comment": canaries[3],
            },
        )
        assert decision.status_code == 200 and decision.json()["status"] == "COMPLETED", (
            decision.text
        )
        reviewed = await settled(ops, patient, workflow)
        assert "review" in reviewed.mlflow_runs
        assert reviewed.mlflow_runs["review"] != reviewed.mlflow_runs["execution"]
        assert next(s.ended_at for s in reviewed.spans if s.stage == "execution") == execution_end
        assert any(
            s.review_event_id == view.review.review_id and s.outcome == "approved"
            for s in reviewed.spans
        )
        downloaded = ml.download_artifacts(
            reviewed.mlflow_runs["review"], "lineage.json", dst_path=str(tmp_path / "readback")
        )
        exported = json.loads(__import__("pathlib").Path(downloaded).read_text())
        assert any(
            span["span_id"] == decision.headers["X-Execution-Request-ID"]
            for span in exported["spans"]
        )
        second = ml.get_run(reviewed.mlflow_runs["review"])
        assert second.data.tags["execution_run_id"] == first.info.run_id
        for run_id in reviewed.mlflow_runs.values():
            run = ml.get_run(run_id)
            data = json.dumps(run.data.to_dictionary())
            assert all(value not in data for value in [*canaries, str(patient), token, note])
        for path in (tmp_path / "mlflow-artifacts").rglob("*.json"):
            assert all(
                value not in path.read_text() for value in [*canaries, str(patient), token, note]
            )
        assert all(value not in caplog.text for value in [*canaries, str(patient), token, note])
        from mage_med_backend.logging import JsonFormatter

        formatted_logs = "\n".join(JsonFormatter().format(record) for record in caplog.records)
        assert all(value not in formatted_logs for value in [*canaries, str(patient), token, note])
        summary = await client.get(f"/api/v1/patients/{patient}/operations", headers=headers)
        assert summary.status_code == 200 and summary.json()["sample_count"] >= 1
        assert summary.json()["p95_latency_ms"] is None
        other = uuid4()
        denied = await client.get(
            f"/api/v1/patients/{other}/runs/{workflow}/lineage",
            headers={**headers, "X-Patient-Scope": str(other)},
        )
        assert denied.status_code == 403
        assert account.user_id


@pytest.mark.anyio
async def test_mlflow_outage_keeps_clinical_ledger_and_has_no_automatic_retry(
    mcp_server, monkeypatch
):
    app, service, context, _, _ = mcp_server
    calls = []

    def unavailable(*args):
        calls.append(1)
        raise OSError("CANARY_SECRET_MUST_NOT_BE_LOGGED")

    monkeypatch.setattr("mage_med_backend.operations.service.local_client", unavailable)
    pending = service.create(
        context.patient_id,
        CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime(2026, 12, 3, tzinfo=UTC)),
        actor_id="synthetic-outage-reviewer",
    )
    result = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert result.status == "AWAITING_REVIEW"
    obs = await settled(
        app.state.operations_service, context.patient_id, result.context.workflow_id, "degraded"
    )
    assert obs.tracking_error == "mlflow_unavailable_or_write_failed" and not obs.mlflow_runs
    count = len(calls)
    await asyncio.sleep(0.7)
    assert len(calls) == count == 1
    assert service.store.traces(context.patient_id, result.context.workflow_id)
    assert "CANARY_SECRET" not in obs.model_dump_json()


@pytest.mark.anyio
async def test_failed_workflow_actual_mlflow_outcome_and_clinical_destination_denial(mcp_server):
    app, service, context, _, _ = mcp_server

    async def broken(_):
        raise HarnessError("adapter_unavailable")

    service.registry.tools[ToolName.STRUCTURED] = broken
    pending = service.create(
        context.patient_id,
        CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime(2026, 12, 3, tzinfo=UTC)),
        actor_id="synthetic-failure-reviewer",
    )
    failed = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert failed.status == "FAILED"
    ops = app.state.operations_service
    obs = await settled(ops, context.patient_id, failed.context.workflow_id)
    assert obs.metrics["tool_failures"] == 1
    ml = local_client(ops.settings.runtime_mlflow_database, ops.settings.runtime_mlflow_artifacts)
    assert ml.get_run(obs.mlflow_runs["execution"]).info.status == "FAILED"
    from pathlib import Path

    with pytest.raises(ValueError, match="clinical_store"):
        local_client(Path(service.engine.url.database), ops.settings.runtime_mlflow_artifacts)


def test_tracking_rejects_remote_artifact_destinations():
    from mage_med_backend.operations.mlflow import require_local_artifacts

    for location in (
        "https://host.invalid/artifacts",
        "s3://bucket/key",
        "file://remote-host/share",
    ):
        with pytest.raises(ValueError, match="must_be_local"):
            require_local_artifacts(location)


@pytest.mark.anyio
async def test_failed_delayed_review_does_not_overwrite_successful_execution_run(
    mcp_server, monkeypatch
):
    app, service, context, _, base = mcp_server
    patient = context.patient_id
    password = "synthetic-review-failure-password"
    username = "synthetic-review-failure"
    AuthService(service.engine).create_user(username, password, "Clinician", [patient])
    ops = app.state.operations_service
    async with AsyncClient(base_url=base, trust_env=False, timeout=120) as http:
        login = await http.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        )
        assert login.status_code == 200
        http.headers.update(
            {
                "Authorization": "Bearer " + login.json()["access_token"],
                "X-Patient-Scope": str(patient),
            }
        )
        created = await http.post(
            f"/api/v1/patients/{patient}/runs",
            json={
                "workflow_name": "source_review",
                "idempotency_key": str(uuid4()),
                "as_of": "2026-12-03T00:00:00Z",
            },
        )
        assert created.status_code == 200
        workflow = __import__("uuid").UUID(created.json()["context"]["workflow_id"])
        path = f"/api/v1/patients/{patient}/runs/{workflow}"
        executed = await http.post(path + "/execute")
        assert executed.json()["status"] == "AWAITING_REVIEW"
        before = await settled(ops, patient, workflow)

        async def unavailable(_):
            raise HarnessError("sources_changed")

        monkeypatch.setattr(service.harness, "_review_checkpoint", unavailable)
        view = service.store.view(patient, workflow)
        reviewed = await http.post(
            path + "/review",
            json={
                "review_id": str(view.review.review_id),
                "decision": "APPROVE",
                "comment": "Synthetic software test of an unavailable approval verifier.",
            },
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["error_code"] == "review_source_unavailable"
        after = await settled(ops, patient, workflow)
        assert (
            after.metrics["review_gate_failures"] == 1 and after.metrics["approved_artifacts"] == 0
        )
        client = local_client(
            ops.settings.runtime_mlflow_database, ops.settings.runtime_mlflow_artifacts
        )
        execution = client.get_run(before.mlflow_runs["execution"])
        assert (
            execution.info.status == "FINISHED"
            and execution.data.tags["workflow_state"] == "AWAITING_REVIEW"
        )
        review = client.get_run(after.mlflow_runs["review"])
        assert review.info.status == "FAILED" and review.data.tags["review_state"] == "failed"
