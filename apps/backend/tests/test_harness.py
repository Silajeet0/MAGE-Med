"""Actual SQLite/adapters and authenticated ASGI workflow acceptance."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from embedding_helpers import make_engine
from httpx2 import ASGITransport, AsyncClient
from mage_med_agent_harness.engine import AgentHarness
from mage_med_agent_harness.state import HarnessError
from mage_med_backend.config import Settings
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.main import create_app
from mage_med_backend.persistence.models import ObservationRecord
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_backend.verification.service import VerificationService
from mage_med_contracts.harness import (
    CreateWorkflowRequest,
    ExecutionPolicy,
    ReviewDecision,
    ToolName,
)
from mage_med_contracts.harness import (
    ExecutionStatus as S,
)
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

TOKEN = "test-only-harness-credential-32-characters"


@pytest.mark.anyio
async def test_nonblocking_start_is_idempotent_and_shutdown_cancels_owned_execution(
    harness_service,
):
    service, _, patient = harness_service
    entered = asyncio.Event()
    calls = []

    async def waiting(_context):
        calls.append(True)
        entered.set()
        await asyncio.Event().wait()

    service.registry.tools[ToolName.STRUCTURED] = waiting
    state = service.create(patient, request(), actor_id="unit-background-owner")
    first = await service.harness.start(patient, state.context.workflow_id)
    assert first.status == S.RUNNING
    await asyncio.wait_for(entered.wait(), timeout=2)
    repeated = await service.harness.start(patient, state.context.workflow_id)
    assert repeated.status == S.RUNNING and len(calls) == 1
    await service.harness.close()
    stopped = service.store.get(patient, state.context.workflow_id)
    assert stopped.status == S.CANCELLED and stopped.error_code == "execution_cancelled"
    assert not service.store.artifacts(patient, state.context.workflow_id)


@pytest.fixture
def harness_service(tmp_path):
    engine, scope = make_engine(tmp_path)
    sources = RetrievalStore(engine)
    service = HarnessService(
        engine, sources, VerificationService(sources), policy=ExecutionPolicy()
    )
    yield service, engine, scope.patient_id
    engine.dispose()


def request():
    return CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime(2026, 2, 1, tzinfo=UTC))


@pytest.mark.anyio
async def test_actual_two_modality_workflow_persists_and_resumes_review_without_record_changes(
    harness_service,
):
    service, engine, patient_id = harness_service
    before = service.sources.snapshot(patient_id)
    pending = service.create(patient_id, request(), actor_id="unit-authenticated-reviewer")
    assert pending.status == S.PENDING and pending.context.synthetic
    paused = await service.harness.execute(patient_id, pending.context.workflow_id)
    assert paused.status == S.AWAITING_REVIEW, paused.error_code
    assert paused.steps_used == 4 and paused.tool_calls == 2
    artifacts = service.store.artifacts(patient_id, pending.context.workflow_id)
    assert len(artifacts) == 2 and all(item.structured_fact for item in artifacts[0].evidence)
    assert artifacts[1].evidence and all(item.content for item in artifacts[1].evidence)
    restarted = HarnessService(
        engine, service.sources, service.verification, policy=ExecutionPolicy()
    )
    assert await restarted.harness.execute(patient_id, pending.context.workflow_id) == paused
    view = restarted.store.view(patient_id, pending.context.workflow_id)
    assert view.verification.reference_integrity == "passed"
    assert view.verification.factual_entailment == "requires_human_review"
    accepted = await restarted.harness.review(
        patient_id,
        pending.context.workflow_id,
        ReviewDecision(review_id=view.review.review_id, decision="accept"),
        actor_id="unit-authenticated-reviewer",
    )
    assert accepted.status == S.COMPLETED
    assert restarted.store.view(patient_id, pending.context.workflow_id).review.status == "accepted"
    assert restarted.sources.snapshot(patient_id).fingerprint == before.fingerprint
    assert all(item.review_status == "pending_clinician_review" for item in artifacts)
    trace = service.store.traces(patient_id, pending.context.workflow_id)
    assert [e.sequence for e in trace] == list(range(1, accepted.revision + 2))
    assert trace[-1].event == "review_accepted"
    assert len(service.registry.agents) == 3  # The revised three roles; source_review stays direct.


def test_create_idempotency_and_conflicting_parameters(harness_service):
    service, _, patient_id = harness_service
    packet = request()
    first = service.create(patient_id, packet, actor_id="unit")
    assert service.create(patient_id, packet, actor_id="unit") == first
    with pytest.raises(HarnessError, match="idempotency_conflict"):
        service.create(
            patient_id,
            packet.model_copy(update={"as_of": datetime(2026, 3, 1, tzinfo=UTC)}),
            actor_id="unit",
        )
    assert len(service.store.traces(patient_id, first.context.workflow_id)) == 1


@pytest.mark.parametrize("workflow_name", ["source_review", "mcp_source_review"])
def test_v1_empty_input_workflow_idempotency_hash_remains_compatible(
    harness_service, workflow_name
):
    from mage_med_agent_harness.engine import checksum

    service, _, patient = harness_service
    packet = request().model_copy(update={"workflow_name": workflow_name})
    state = service.create(patient, packet, actor_id="unit")
    definition = service.registry.workflows[workflow_name]
    assert state.request_sha256 == checksum(
        {
            "patient": str(patient),
            "actor": "unit",
            "request": packet.model_dump(
                mode="json",
                exclude={"agent_input", "clinician_question", "revision_of", "reference_options"},
            ),
            "policy": definition.policy.model_dump(mode="json"),
            "definition_sha256": definition.fingerprint(),
            "workflow_version": "1.0.0",
        }
    )


def test_harness_migration_preserves_preexisting_clinical_data(harness_service):
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    service, engine, patient_id = harness_service
    before = service.sources.snapshot(patient_id).fingerprint
    config = Config(Path(__file__).resolve().parents[3] / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", str(engine.url).replace("%", "%%"))
    command.downgrade(config, "0006_embeddings")
    assert service.sources.snapshot(patient_id).fingerprint == before
    command.upgrade(config, "head")
    command.check(config)
    assert service.sources.snapshot(patient_id).fingerprint == before
    assert service.create(patient_id, request(), actor_id="unit").status == S.PENDING


@pytest.mark.anyio
async def test_source_changes_during_review_prevent_completion(harness_service):
    service, engine, patient_id = harness_service
    state = service.create(patient_id, request(), actor_id="unit")
    await service.harness.execute(patient_id, state.context.workflow_id)
    review = service.store.view(patient_id, state.context.workflow_id).review
    with Session(engine) as session, session.begin():
        row = session.scalar(
            select(ObservationRecord).where(ObservationRecord.patient_id == str(patient_id))
        )
        row.value_text = "SYNTHETIC changed after verification"
    result = await service.harness.review(
        patient_id,
        state.context.workflow_id,
        ReviewDecision(review_id=review.review_id, decision="accept"),
        actor_id="unit-reviewer",
    )
    assert result.status == S.FAILED and result.error_code == "review_source_unavailable"
    assert service.store.view(patient_id, state.context.workflow_id).review.status != "accepted"


@pytest.mark.anyio
async def test_source_change_between_review_verifier_and_commit_is_rejected(harness_service):
    service, engine, patient_id = harness_service
    state = service.create(patient_id, request(), actor_id="unit")
    await service.harness.execute(patient_id, state.context.workflow_id)
    review = service.store.view(patient_id, state.context.workflow_id).review
    original = service.harness.checkpoint

    async def changed_after_check(context, artifacts):
        report = await original(context, artifacts)
        with Session(engine) as session, session.begin():
            row = session.scalar(
                select(ObservationRecord).where(ObservationRecord.patient_id == str(patient_id))
            )
            row.value_text = "SYNTHETIC changed in the final publication gap"
        return report

    service.harness.checkpoint = changed_after_check
    result = await service.harness.review(
        patient_id,
        state.context.workflow_id,
        ReviewDecision(review_id=review.review_id, decision="accept"),
        actor_id="unit-reviewer",
    )
    assert result.status == S.FAILED and result.error_code == "review_sources_changed"
    assert service.store.view(patient_id, state.context.workflow_id).review.status != "accepted"
    assert not any(
        event.event == "review_accepted"
        for event in service.store.traces(patient_id, state.context.workflow_id)
    )


@pytest.mark.anyio
async def test_stale_checkpoint_cannot_overwrite_another_worker_cancellation(harness_service):
    service, _, patient_id = harness_service
    state = service.create(patient_id, request(), actor_id="unit")
    other_worker = AgentHarness(service.registry, service.store, service.checkpoint)
    other_worker.cancel(patient_id, state.context.workflow_id)
    with pytest.raises(HarnessError, match="checkpoint_conflict"):
        service.harness._save(state, status=S.RUNNING)
    assert service.store.get(patient_id, state.context.workflow_id).status == S.CANCELLED
    assert not service.store.artifacts(patient_id, state.context.workflow_id)


@pytest.mark.anyio
async def test_completion_cannot_skip_authenticated_review_event(harness_service):
    service, _, patient_id = harness_service
    state = service.create(patient_id, request(), actor_id="unit")
    paused = await service.harness.execute(patient_id, state.context.workflow_id)
    assert paused.status == S.AWAITING_REVIEW
    with pytest.raises(HarnessError, match="invalid_transition"):
        service.harness._save(paused, status=S.COMPLETED)
    assert service.store.get(patient_id, state.context.workflow_id).status == S.AWAITING_REVIEW


@pytest.mark.anyio
async def test_timeout_and_policy_denial_are_persisted_by_actual_sqlite(harness_service):
    from dataclasses import replace

    service, engine, patient_id = harness_service
    timed = HarnessService(
        engine,
        service.sources,
        service.verification,
        policy=ExecutionPolicy(step_timeout_seconds=0.001, retry_limit=0),
    )
    state = timed.create(patient_id, request(), actor_id="unit")
    result = await timed.harness.execute(patient_id, state.context.workflow_id)
    assert result.status == S.FAILED and result.error_code == "step_timeout"
    assert timed.store.get(patient_id, state.context.workflow_id) == result
    assert not timed.store.artifacts(patient_id, state.context.workflow_id)
    definition = service.registry.workflows["source_review"]
    service.registry.workflows[definition.name] = replace(definition, permissions=())
    state = service.create(patient_id, request(), actor_id="unit")
    result = await service.harness.execute(patient_id, state.context.workflow_id)
    assert (
        result.status == S.FAILED and result.error_code == "tool_denied" and result.tool_calls == 0
    )
    assert any(
        event.event == "policy_denied"
        for event in service.store.traces(patient_id, state.context.workflow_id)
    )


@pytest.mark.anyio
async def test_sqlite_artifacts_and_traces_are_immutable(harness_service):
    service, engine, patient_id = harness_service
    state = service.create(patient_id, request(), actor_id="unit")
    await service.harness.execute(patient_id, state.context.workflow_id)
    for table in ("harness_traces", "harness_artifacts"):
        for verb in ("UPDATE", "DELETE"):
            sql = (
                f"UPDATE {table} SET sequence=sequence"
                if verb == "UPDATE"
                else f"DELETE FROM {table}"
            )
            with engine.begin() as connection, pytest.raises(IntegrityError, match="immutable"):
                connection.execute(text(sql))


@pytest.mark.anyio
async def test_workflow_api_auth_scope_idempotency_review_and_content_free_trace(
    harness_service, capsys
):
    _service, engine, patient_id = harness_service
    app = create_app(Settings(database_url=str(engine.url), harness_api_token=SecretStr(TOKEN)))
    headers = {"Authorization": f"Bearer {TOKEN}", "X-Patient-Scope": str(patient_id)}
    base = f"/api/v1/patients/{patient_id}/workflows"
    packet = request().model_dump(mode="json")
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        unauthorized = await client.post(base, json=packet)
        assert unauthorized.status_code == 401
        assert unauthorized.headers["WWW-Authenticate"] == "Bearer"
        assert (
            await client.post(base, json=packet, headers={"Authorization": f"Bearer {TOKEN}"})
        ).status_code == 403
        denied = {**headers, "X-Patient-Scope": str(uuid4())}
        assert (await client.post(base, json=packet, headers=denied)).status_code == 403
        invalid = {**packet, "permissions": ["prescribe"]}
        assert (await client.post(base, json=invalid, headers=headers)).status_code == 422
        first = await client.post(base, json=packet, headers=headers)
        assert first.status_code == 200, first.text
        created = first.json()
        run_path = base + "/" + created["context"]["workflow_id"]
        assert (await client.post(base, json=packet, headers=headers)).json() == created
        running = await client.post(run_path + "/execute", headers=headers)
        assert running.status_code == 200 and running.json()["status"] == "AWAITING_REVIEW", (
            running.text
        )
        view = (await client.get(run_path, headers=headers)).json()
        trace = await client.get(run_path + "/trace", headers=headers)
        assert trace.status_code == 200 and "SYNTHETIC" not in trace.text
        assert str(patient_id) not in trace.text and TOKEN not in trace.text
        artifacts = (await client.get(run_path + "/artifacts", headers=headers)).json()
        assert len(artifacts) == 2
        other_id = uuid4()
        wrong_path = run_path.replace(str(patient_id), str(other_id))
        assert (
            await client.get(wrong_path, headers={**headers, "X-Patient-Scope": str(other_id)})
        ).status_code == 404
        decision = {"review_id": view["review"]["review_id"], "decision": "accept"}
        assert (await client.post(run_path + "/review", json=decision)).status_code == 401
        accepted = await client.post(run_path + "/review", json=decision, headers=headers)
        assert accepted.status_code == 200 and accepted.json()["status"] == "COMPLETED", (
            accepted.text
        )
        assert (
            await client.post(run_path + "/review", json=decision, headers=headers)
        ).json() == accepted.json()
        conflict = {**decision, "decision": "reject"}
        assert (
            await client.post(run_path + "/review", json=conflict, headers=headers)
        ).status_code == 409
        assert (await client.post(run_path + "/cancel", headers=headers)).json()[
            "status"
        ] == "COMPLETED"
    logs = capsys.readouterr().err
    assert TOKEN not in logs and "SYNTHETIC" not in logs and str(patient_id) not in logs


@pytest.mark.anyio
async def test_workflow_api_unconfigured_auth_is_explicitly_unavailable(harness_service):
    _, engine, patient_id = harness_service
    app = create_app(Settings(database_url=str(engine.url), harness_api_token=None))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        result = await client.post(
            f"/api/v1/patients/{patient_id}/workflows", json=request().model_dump(mode="json")
        )
        assert result.status_code == 503 and "not configured" in result.text


@pytest.mark.anyio
async def test_api_cancel_interrupts_running_task_on_same_loop(harness_service):
    _, engine, patient_id = harness_service
    app = create_app(Settings(database_url=str(engine.url), harness_api_token=SecretStr(TOKEN)))
    entered = asyncio.Event()
    runtime = app.state.harness_service
    original = runtime.registry.tools[ToolName.STRUCTURED]

    async def slow_read(context):
        entered.set()
        await asyncio.sleep(10)
        return await original(context)

    runtime.registry.tools[ToolName.STRUCTURED] = slow_read
    headers = {"Authorization": f"Bearer {TOKEN}", "X-Patient-Scope": str(patient_id)}
    base = f"/api/v1/patients/{patient_id}/workflows"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        created = (
            await client.post(base, json=request().model_dump(mode="json"), headers=headers)
        ).json()
        path = base + "/" + created["context"]["workflow_id"]
        execution = asyncio.create_task(client.post(path + "/execute", headers=headers))
        await asyncio.wait_for(entered.wait(), 3)
        cancelled = await client.post(path + "/cancel", headers=headers)
        assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
        finished = await execution
        assert finished.status_code == 200 and finished.json()["status"] == "CANCELLED"
        assert (
            runtime.store.get(patient_id, UUID(created["context"]["workflow_id"])).status
            == S.CANCELLED
        )
