"""Review cycles preserve immutable originals and clinical source records."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.harness import CreateWorkflowRequest, ReviewDecision
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from test_harness import harness_service as harness_service


@pytest.mark.anyio
async def test_revision_cycles_duplicate_approval_identity_and_immutable_history(harness_service):
    service, engine, patient = harness_service
    before = service.sources.snapshot(patient).fingerprint
    parent = None
    for action in ("REQUEST_REVISION", "REQUEST_REVISION", "APPROVE"):
        state = service.create(
            patient,
            CreateWorkflowRequest(
                idempotency_key=uuid4(),
                as_of=datetime(2026, 2, 1, tzinfo=UTC),
                revision_of=parent,
            ),
            actor_id="research-owner",
        )
        run = state.context.workflow_id
        await service.harness.execute(patient, run)
        originals = service.store.artifacts(patient, run)
        view = service.store.view(patient, run)
        decision = ReviewDecision(
            review_id=view.review.review_id,
            decision=action,
            comment="Synthetic research packet review only.",
        )
        reviewed = await service.harness.review(patient, run, decision, actor_id="reviewer-1")
        assert reviewed.status == ("COMPLETED" if action == "APPROVE" else "FAILED")
        assert (
            await service.harness.review(patient, run, decision, actor_id="reviewer-1") == reviewed
        )
        with pytest.raises(HarnessError, match="idempotency_conflict"):
            await service.harness.review(patient, run, decision, actor_id="different-reviewer")
        with pytest.raises(HarnessError, match="invalid_transition"):
            await service.harness.review(
                patient,
                run,
                ReviewDecision(
                    review_id=view.review.review_id, decision="REJECT", comment="Changed decision."
                ),
                actor_id="reviewer-1",
            )
        history = service.store.history(patient, run)
        assert len(history) == 1 and history[0].decision == action
        assert history[0].revision_of == parent and history[0].reviewer_id == "reviewer-1"
        assert service.store.artifacts(patient, run)[:-1] == originals
        assert service.sources.snapshot(patient).fingerprint == before
        with engine.begin() as connection, pytest.raises(IntegrityError):
            connection.execute(
                text("UPDATE harness_artifacts SET artifact_json = '{}' WHERE workflow_id = :run"),
                {"run": str(run)},
            )
        parent = run
    with pytest.raises(HarnessError, match="invalid_transition"):
        service.create(
            patient,
            CreateWorkflowRequest(
                idempotency_key=uuid4(), as_of=datetime.now(UTC), revision_of=parent
            ),
            actor_id="research-owner",
        )


@pytest.mark.anyio
async def test_pending_decision_history_audit_api_and_denied_scope(tmp_path):
    from embedding_helpers import make_engine
    from httpx2 import ASGITransport, AsyncClient
    from mage_med_backend.config import Settings
    from mage_med_backend.main import create_app
    from pydantic import SecretStr

    engine, scope = make_engine(tmp_path)
    settings = Settings(
        database_url=str(engine.url),
        harness_api_token=SecretStr("review-test-secret-at-least-32-characters"),
        harness_actor_id="authenticated-reviewer",
    )
    app = create_app(settings)
    service = app.state.harness_service
    state = service.create(
        scope.patient_id,
        CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime(2026, 2, 1, tzinfo=UTC)),
        actor_id="owner",
    )
    run = state.context.workflow_id
    await service.harness.execute(scope.patient_id, run)
    path = f"/api/v1/patients/{scope.patient_id}/workflows"
    headers = {
        "Authorization": "Bearer " + settings.harness_api_token.get_secret_value(),
        "X-Patient-Scope": str(scope.patient_id),
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", headers=headers
    ) as client:
        pending = await client.get(path + "/pending-reviews")
        assert pending.status_code == 200 and len(pending.json()) == 1
        body = {
            "review_id": pending.json()[0]["review"]["review_id"],
            "decision": "APPROVE",
            "comment": "Research-only fixture inspection.",
        }
        url = path + f"/{run}/review"
        assert (
            await client.post(url, json=body, headers={"Authorization": "Bearer forged"})
        ).status_code == 401
        assert (
            await client.post(url, json=body, headers={"X-Patient-Scope": str(uuid4())})
        ).status_code == 403
        assert (await client.post(url, json=body)).status_code == 200
        assert (await client.post(url, json=body)).status_code == 200
        history = (await client.get(path + f"/{run}/review-history")).json()
        assert len(history) == 1 and history[0]["reviewer_id"] == "authenticated-reviewer"
        assert (await client.get(path + "/pending-reviews")).json() == []
        audit = (await client.get(path + f"/{run}/audit")).json()
        assert audit[-1]["event"] == "review_accepted" and body["comment"] not in str(audit)
    engine.dispose()
