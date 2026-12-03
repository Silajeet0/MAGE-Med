"""Real accounts and policy tests; no auth dependency overrides or clinical models."""

import json
import secrets
from uuid import uuid4

import pytest
from embedding_helpers import make_engine
from fastapi import HTTPException
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.auth import principal_context
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app
from mage_med_backend.persistence.models import LocalTokenRecord, LocalUserRecord
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_mcp_protocol import mcp_server as mcp_server


@pytest.mark.anyio
@pytest.mark.neo4j_smoke
async def test_real_account_graph_api_scopes_shared_concept_provenance(tmp_path):
    import os
    from pathlib import Path

    from mage_med_backend.graph_sync import GraphSyncService
    from mage_med_backend.importing import FhirImportService
    from mage_med_backend.retrieval.store import RetrievalStore
    from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver

    if os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1":
        pytest.skip("requires explicitly enabled isolated Neo4j")
    namespace = uuid4().hex
    engine, scope = make_engine(tmp_path, dataset_id="graph-api-a-" + namespace)
    fixture = (
        Path(__file__).resolve().parents[3] / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"
    )
    original = fixture.read_bytes()
    original_id = next(
        e["resource"]["id"]
        for e in json.loads(original)["entry"]
        if e["resource"]["resourceType"] == "Patient"
    )
    imported = FhirImportService(engine, max_bytes=1048576).import_bytes(
        original.replace(original_id.encode(), str(uuid4()).encode()),
        original_filename=fixture.name,
        source_locator="synthetic://graph-api-b",
        dataset_id="graph-api-b-" + namespace,
        synthetic_seed=20261123,
    )
    other = next(r.normalized_id for r in imported.resources if r.resource_type == "Patient")
    assert other is not None and other != scope.patient_id
    settings = Settings(database_url=str(engine.url))
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    repository = Neo4jGraphRepository(driver, database=settings.neo4j_database)
    try:
        for patient in (scope.patient_id, other):
            GraphSyncService(engine, repository).synchronize(patient_id=patient)
        app = create_app(settings, retrieval_graph=repository)
        password = secrets.token_urlsafe(48)
        app.state.auth_service.create_user(
            "scoped-graph-reader", password, "Clinician", [scope.patient_id]
        )
        allowed = {
            str(e.source.source_artifact_id)
            for e in RetrievalStore(engine).snapshot(scope.patient_id).evidence.values()
        }
        async with (
            app.router.lifespan_context(app),
            AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
        ):
            login = await client.post(
                "/api/v1/auth/login", json={"username": "scoped-graph-reader", "password": password}
            )
            assert login.status_code == 200
            headers = {"Authorization": "Bearer " + login.json()["access_token"]}
            response = await client.get(
                f"/api/v1/patients/{scope.patient_id}/graph", headers=headers
            )
            assert response.status_code == 200
            assert all(n["source_artifact_id"] in allowed for n in response.json()["nodes"])
            assert (
                await client.get(f"/api/v1/patients/{other}/graph", headers=headers)
            ).status_code == 403
    finally:
        for patient in (scope.patient_id, other):
            driver.execute_query(
                "MATCH (n:TemporalPatientTier {patient_id:$p}) DETACH DELETE n",
                p=str(patient),
                database_=settings.neo4j_database,
            )
        driver.close()
        engine.dispose()


@pytest.mark.anyio
async def test_real_account_api_roles_scope_token_storage_revocation_and_openapi(tmp_path, capsys):
    engine, scope = make_engine(tmp_path)
    app = create_app(Settings(database_url=str(engine.url), api_max_body_bytes=2048))
    auth = app.state.auth_service
    from pathlib import Path

    from mage_med_backend.importing import FhirImportService

    fixture = (
        Path(__file__).resolve().parents[3] / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"
    )
    second_bundle = json.loads(fixture.read_bytes())
    fictional_patient = next(
        entry["resource"]
        for entry in second_bundle["entry"]
        if entry["resource"]["resourceType"] == "Patient"
    )
    fictional_patient["name"][0]["text"] = "SYNTHETIC second authorization fixture patient"
    fictional_patient["identifier"][0]["value"] = "SYNTHETIC-AUTH-SECOND"
    second = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        json.dumps(second_bundle).encode(),
        original_filename=fixture.name,
        source_locator="fixture://second-fictional-patient",
        dataset_id="auth-second-fictional",
        synthetic_seed=20261123,
    )
    other_patient = next(
        item.normalized_id for item in second.resources if item.resource_type == "Patient"
    )
    assert other_patient != scope.patient_id
    password = secrets.token_urlsafe(24)
    users = {
        role: auth.create_user(role.lower(), password, role, [scope.patient_id])
        for role in ("Clinician", "Researcher", "Admin")
    }
    auth.create_user("unassigned", password, "Clinician", [])
    base = f"/api/v1/patients/{scope.patient_id}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get(base)).status_code == 401
        tokens = {}
        for name in ("clinician", "researcher", "admin", "unassigned"):
            login = await client.post(
                "/api/v1/auth/login", json={"username": name, "password": password}
            )
            assert login.status_code == 200, login.text
            tokens[name] = {"Authorization": "Bearer " + login.json()["access_token"]}
        assert (await client.get(base, headers=tokens["clinician"])).status_code == 200
        assert (
            await client.get(
                f"/api/v1/patients/{other_patient}",
                headers={**tokens["clinician"], "X-Patient-Scope": str(other_patient)},
            )
        ).status_code == 403
        assert (
            await client.get(
                base, headers={**tokens["clinician"], "X-Patient-Scope": str(other_patient)}
            )
        ).status_code == 403
        listing = (await client.get("/api/v1/patients", headers=tokens["clinician"])).json()
        assert listing["page"]["total"] == 1
        assert len(listing["items"]) == 1

        denied = await client.get(
            base, headers={**tokens["unassigned"], "X-Patient-Scope": str(scope.patient_id)}
        )
        assert denied.status_code == 403
        assert denied.headers["X-Request-ID"] == denied.json()["error"]["request_id"]
        assert (await client.get("/api/v1/patients", headers=tokens["unassigned"])).json()[
            "items"
        ] == []
        assert (
            await client.get(base + "/timeline", headers=tokens["researcher"])
        ).status_code == 200
        for url, body in (
            (base + "/workflows/" + str(uuid4()) + "/review", {}),
            ("/api/v1/import/fhir", {}),
            (
                "/api/v1/admin/users/" + str(users["Clinician"].user_id) + "/permissions",
                {"role": "Admin", "patient_ids": []},
            ),
        ):
            assert (
                await client.post(url, json=body, headers=tokens["researcher"])
            ).status_code == 403
        assert (
            await client.post(
                "/api/v1/auth/login",
                json={"username": "clinician", "password": password, "role": "Admin"},
            )
        ).status_code == 422
        for suffix in (
            "/timeline",
            "/notes",
            "/retrieval",
            "/graph",
            "/evidence/" + str(uuid4()),
            "/runs/pending-reviews",
        ):
            r = (
                await client.get(base + suffix, headers=tokens["unassigned"])
                if suffix != "/retrieval"
                else await client.post(
                    base + suffix, headers=tokens["unassigned"], json={"query": "synthetic"}
                )
            )
            assert r.status_code == 403, (suffix, r.text)
        imports = await client.get("/api/v1/imports", headers=tokens["admin"], params={"limit": 1})
        assert imports.status_code == 200 and imports.json()["total"] == 3
        assert len(imports.json()["items"]) == 1
        assert (await client.get("/api/v1/imports", headers=tokens["clinician"])).status_code == 403
        who = (await client.get("/api/v1/auth/me", headers=tokens["clinician"])).json()
        assert who["role"] == "Clinician"
        actor = users["Clinician"]
        marker = principal_context.set(actor)
        try:
            with pytest.raises(HTTPException):
                app.state.clinical_data_service.get_patient(uuid4())
            with pytest.raises(HTTPException):
                app.state.retrieval_service.store.snapshot(uuid4())
        finally:
            principal_context.reset(marker)
        forged = users["Researcher"].model_copy(update={"role": "Admin"})
        marker = principal_context.set(forged)
        try:
            with pytest.raises(HTTPException):
                app.state.clinical_data_service.data_quality_report()
        finally:
            principal_context.reset(marker)
        changed = await client.post(
            f"/api/v1/admin/users/{actor.user_id}/permissions",
            headers=tokens["admin"],
            json={"role": "Clinician", "patient_ids": [], "disabled": False},
        )
        assert changed.status_code == 200, changed.text
        assert (await client.get(base, headers=tokens["clinician"])).status_code == 403
        too_big = await client.post("/api/v1/auth/login", content=b"x" * 4097)
        assert too_big.status_code == 413
        assert (
            await client.post("/api/v1/auth/logout", headers=tokens["clinician"])
        ).status_code == 200
        assert (await client.get(base, headers=tokens["clinician"])).status_code == 401
        audit = await client.get("/api/v1/admin/audit", headers=tokens["admin"])
        assert audit.status_code == 200 and audit.json()["items"]
        serialized = json.dumps(audit.json())
        assert password not in serialized and str(scope.patient_id) not in serialized
        schema = (await client.get("/openapi.json")).json()
        assert schema["paths"][base.replace(str(scope.patient_id), "{patient_id}")]["get"][
            "security"
        ]
        assert "/api/v1/patients/{patient_id}/runs" in schema["paths"]
    with Session(engine) as session:
        row = session.scalar(select(LocalUserRecord).where(LocalUserRecord.username == "clinician"))
        assert password not in row.password_hash and ":" in row.password_hash
        assert all(
            "Bearer" not in row.token_hash and len(row.token_hash) == 64
            for row in session.scalars(select(LocalTokenRecord))
        )
    with engine.begin() as connection, pytest.raises(IntegrityError):
        connection.execute(text("DELETE FROM access_audit"))
    logs = capsys.readouterr().err
    assert password not in logs
    assert str(scope.patient_id) not in logs and str(other_patient) not in logs
    assert all(header["Authorization"] not in logs for header in tokens.values())
    engine.dispose()


@pytest.mark.anyio
async def test_token_expiry_disabled_accounts_research_real_denial_and_login_lockout(tmp_path):
    from mage_med_backend.auth import digest
    from mage_med_backend.persistence.models import PatientRecord

    engine, scope = make_engine(tmp_path)
    app = create_app(Settings(database_url=str(engine.url)))
    auth = app.state.auth_service
    secret = secrets.token_urlsafe(24)
    user = auth.create_user("research", secret, "Researcher", [scope.patient_id])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:

        async def login(password):
            return await client.post(
                "/api/v1/auth/login", json={"username": "research", "password": password}
            )

        good = await login(secret)
        token = good.json()["access_token"]
        headers = {"Authorization": "Bearer " + token}
        with Session(engine) as session, session.begin():
            row = session.get(PatientRecord, str(scope.patient_id))
            row.provenance = {
                **row.provenance,
                "synthetic": False,
            }  # Fictional adversarial metadata only.
        assert (
            await client.get(f"/api/v1/patients/{scope.patient_id}", headers=headers)
        ).status_code == 403
        assert (await client.get("/api/v1/patients", headers=headers)).json()["items"] == []
        with Session(engine) as session, session.begin():
            row = session.get(LocalTokenRecord, digest(token))
            row.expires_at = 0
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401
        for _ in range(5):
            assert (await login(secrets.token_urlsafe(24))).status_code == 401
        assert (await login(secret)).status_code == 401
        with Session(engine) as session, session.begin():
            row = session.get(LocalUserRecord, str(user.user_id))
            row.blocked_until = 0
            row.disabled = True
        assert (await login(secret)).status_code == 401
    engine.dispose()


@pytest.mark.anyio
async def test_all_clinical_routes_require_auth_and_api_cannot_inject_principal(tmp_path):
    engine, _scope = make_engine(tmp_path)
    app = create_app(Settings(database_url=str(engine.url)))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        schema = (await client.get("/openapi.json")).json()
        for path, methods in schema["paths"].items():
            if path.startswith("/api/v1/health/") or path == "/api/v1/auth/login":
                continue
            import re

            target = re.sub(r"\{[^}]+\}", str(uuid4()), path)
            for method, operation in methods.items():
                if method not in {"get", "post"}:
                    continue
                assert operation.get("security"), path
                response = await client.request(method.upper(), target, json={})
                assert response.status_code == 401, (path, method, response.text)
                assert "request_id" in response.json()["error"]
    engine.dispose()


@pytest.mark.anyio
async def test_authenticated_api_workflow_review_preserves_patient_and_originals(tmp_path):
    import asyncio
    from datetime import UTC, datetime

    from mage_med_contracts.harness import CreateWorkflowRequest

    engine, scope = make_engine(tmp_path)
    app = create_app(Settings(database_url=str(engine.url)))
    password = secrets.token_urlsafe(24)
    user = app.state.auth_service.create_user("reviewer", password, "Clinician", [scope.patient_id])
    before = app.state.retrieval_service.store.snapshot(scope.patient_id).fingerprint
    path = f"/api/v1/patients/{scope.patient_id}/runs"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        login = await client.post(
            "/api/v1/auth/login", json={"username": "reviewer", "password": password}
        )
        headers = {
            "Authorization": "Bearer " + login.json()["access_token"],
            "X-Patient-Scope": str(scope.patient_id),
        }
        created = await client.post(
            path,
            headers=headers,
            json=CreateWorkflowRequest(
                idempotency_key=uuid4(), as_of=datetime(2026, 11, 27, tzinfo=UTC)
            ).model_dump(mode="json"),
        )
        assert created.status_code == 200, created.text
        page = await client.get(path, headers=headers, params={"status": "PENDING", "limit": 1})
        assert page.status_code == 200 and page.json()["total"] == 1
        assert len(page.json()["items"]) == 1
        path += "/" + created.json()["context"]["workflow_id"]
        assert created.json()["context"]["actor_id"] == str(user.user_id)
        assert (await client.post(path + "/start", headers=headers)).status_code == 202
        async with asyncio.timeout(15):
            while True:
                status = (await client.get(path + "/status", headers=headers)).json()
                if status["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
                    break
                await asyncio.sleep(0.05)
        assert status["status"] == "AWAITING_REVIEW", status
        original = (await client.get(path + "/artifacts", headers=headers)).json()
        view = (await client.get(path + "/result", headers=headers)).json()
        decision = await client.post(
            path + "/review",
            headers=headers,
            json={
                "review_id": view["review"]["review_id"],
                "decision": "APPROVE",
                "comment": "Synthetic research packet only.",
            },
        )
        assert decision.status_code == 200 and decision.json()["status"] == "COMPLETED", (
            decision.text
        )
        history = (await client.get(path + "/review-history", headers=headers)).json()
        assert history[0]["reviewer_id"] == str(user.user_id)
        assert (await client.get(path + "/artifacts", headers=headers)).json()[:-1] == original
    assert app.state.retrieval_service.store.snapshot(scope.patient_id).fingerprint == before
    engine.dispose()


@pytest.mark.anyio
async def test_real_mcp_rechecks_account_grants_independently(mcp_server):
    from datetime import UTC, datetime, timedelta

    from mage_med_contracts.harness import CreateWorkflowRequest, ExecutionStatus
    from mage_med_contracts.mcp import McpToolName, PatientToolInput

    app, service, fixture_context, _, base = mcp_server
    user = app.state.auth_service.create_user(
        "mcp-clinician", secrets.token_urlsafe(24), "Clinician", [fixture_context.patient_id]
    )
    pending = service.create(
        fixture_context.patient_id,
        CreateWorkflowRequest(
            workflow_name="mcp_source_review", idempotency_key=uuid4(), as_of=datetime.now(UTC)
        ),
        actor_id=str(user.user_id),
    )
    state = service.harness._save(
        pending,
        status=ExecutionStatus.RUNNING,
        deadline_at=datetime.now(UTC) + timedelta(seconds=60),
    )
    context = state.context
    result = await service.mcp_client.invoke(
        context, McpToolName.SUMMARY, PatientToolInput(patient_id=context.patient_id)
    )
    assert result.patient_id == context.patient_id
    grant = service.mcp_client.grant(context, McpToolName.SUMMARY)
    credential = service.mcp_signer.sign(grant)
    with Session(service.engine) as session, session.begin():
        row = session.get(LocalUserRecord, str(user.user_id))
        row.patient_ids = []
    async with AsyncClient(base_url=base, trust_env=False) as client:
        denied = await client.post(
            "/mcp", json={}, headers={"Authorization": "Bearer " + credential}
        )
        assert denied.status_code == 403


@pytest.mark.anyio
async def test_reference_workflow_real_account_scope_corpus_authorization_and_query_minimization(
    tmp_path,
):
    from datetime import UTC, datetime

    from test_reference_corpus import CORPUS

    engine, scope = make_engine(tmp_path)
    app = create_app(Settings(database_url=str(engine.url)))
    app.state.reference_retrieval_service.corpus.import_package(CORPUS)
    secret = secrets.token_urlsafe(32)
    app.state.auth_service.create_user(
        "reference-clinician", secret, "Clinician", [scope.patient_id]
    )
    path = f"/api/v1/patients/{scope.patient_id}/runs"
    payload = {
        "workflow_name": "clinical_intelligence_reference",
        "clinician_question": "HbA1c PRIVATE-QUESTION-CANARY",
        "as_of": datetime(2026, 12, 3, tzinfo=UTC).isoformat(),
        "idempotency_key": str(uuid4()),
        "reference_options": {
            "corpus_id": "medlineplus-diabetes",
            "corpus_version": "1.0.0",
            "mode": "hybrid",
        },
    }
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        assert (await client.post(path, json=payload)).status_code == 401
        login = await client.post(
            "/api/v1/auth/login", json={"username": "reference-clinician", "password": secret}
        )
        headers = {
            "Authorization": "Bearer " + login.json()["access_token"],
            "X-Patient-Scope": str(scope.patient_id),
        }
        created = await client.post(path, json=payload, headers=headers)
        assert created.status_code == 200, created.text
        reference = created.json()["context"]["reference_request"]
        assert "PRIVATE-QUESTION-CANARY" not in reference["query"] and reference["concept_ids"]
        unauthorized = await client.post(
            f"/api/v1/patients/{uuid4()}/runs", json=payload, headers=headers
        )
        assert unauthorized.status_code == 403
        bad = {
            **payload,
            "idempotency_key": str(uuid4()),
            "reference_options": {**payload["reference_options"], "corpus_version": "not-granted"},
        }
        denied = await client.post(path, json=bad, headers=headers)
        assert (
            denied.status_code == 403 and denied.json()["error"]["code"] == "reference_scope_denied"
        )
    engine.dispose()
