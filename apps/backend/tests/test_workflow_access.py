"""Server role/patient grants gate every workflow route before chart/tool access."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from embedding_helpers import make_engine
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app
from mage_med_backend.persistence.models import PatientRecord
from mage_med_contracts.harness import CreateWorkflowRequest
from pydantic import SecretStr
from sqlalchemy.orm import Session

TOKEN = "test-only-local-workflow-access-credential"


@pytest.mark.anyio
@pytest.mark.parametrize("denial", ["role", "grant", "ungranted_non_synthetic"])
async def test_server_denies_even_matching_patient_headers_before_chart_access(
    tmp_path, monkeypatch, denial
):
    engine, scope = make_engine(tmp_path)
    settings = Settings(database_url=str(engine.url), harness_api_token=SecretStr(TOKEN))
    app = create_app(settings)
    service = app.state.harness_service
    request = CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime.now(UTC))
    state = service.create(scope.patient_id, request, actor_id=settings.harness_actor_id)
    if denial == "role":
        settings.harness_actor_role = "observer"
    elif denial == "grant":
        settings.harness_allowed_patient_ids = {uuid4()}
    else:
        # Metadata-only adversarial fixture; contains no real patient data.
        with Session(engine) as session, session.begin():
            patient = session.get(PatientRecord, str(scope.patient_id))
            patient.provenance = {**patient.provenance, "synthetic": False}

    def no_chart(*_args, **_kwargs):
        pytest.fail("denied request reached clinical sources")

    monkeypatch.setattr(service.sources, "snapshot", no_chart)
    path = f"/api/v1/patients/{scope.patient_id}/workflows"
    run = path + f"/{state.context.workflow_id}"
    headers = {"Authorization": "Bearer " + TOKEN, "X-Patient-Scope": str(scope.patient_id)}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for method, url, body in (
            ("POST", path, request.model_dump(mode="json")),
            ("GET", path + "/agents", None),
            ("GET", path + "/pending-reviews", None),
            ("GET", run + "/review-history", None),
            ("GET", run + "/audit", None),
            ("GET", run, None),
            ("GET", run + "/status", None),
            ("GET", run + "/result", None),
            ("GET", run + "/trace", None),
            ("GET", run + "/artifacts", None),
            ("POST", run + "/start", None),
            ("POST", run + "/execute", None),
            ("POST", run + "/cancel", None),
            ("POST", run + "/review", {"review_id": str(uuid4()), "decision": "accept"}),
        ):
            response = await client.request(method, url, json=body, headers=headers)
            assert response.status_code == 403, (url, response.text)
    assert service.store.get(scope.patient_id, state.context.workflow_id) == state
    assert len(service.store.traces(scope.patient_id, state.context.workflow_id)) == 1
    engine.dispose()
