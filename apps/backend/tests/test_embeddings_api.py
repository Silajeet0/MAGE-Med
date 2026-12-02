from pathlib import Path

import pytest
from embedding_helpers import UnitProvider, make_engine
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app
from mage_med_backend.persistence.models import EmbeddingIndexRecord
from mage_med_contracts.embeddings import EmbeddingModelSpec
from mage_med_retrieval.embedding import SentenceTransformerProvider
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_embeddings import reference_request

from conftest import AvailableConnectivity

pytestmark = pytest.mark.anyio


async def test_embedding_api_build_reload_query_denial_and_reference_separation(
    tmp_path: Path,
    capsys,
) -> None:
    engine, scope = make_engine(tmp_path)
    provider = UnitProvider()
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'embedding.db'}",
        embedding_index_root=tmp_path / "indexes",
    )
    app = create_app(
        settings, neo4j_connectivity=AvailableConnectivity(), embedding_provider=provider
    )
    patient_path = f"/api/v1/patients/{scope.patient_id}/embeddings"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        status = await client.get("/api/v1/embeddings/status")
        assert status.status_code == 200 and status.json()["training_enabled"] is False
        built = await client.post(patient_path + "/indexes")
        assert built.status_code == 200, built.text
        manifest = built.json()["manifest"]
        assert manifest["model"]["model_id"] == "test-only/unit-fixture"
        assert manifest["scope"]["patient_id"] == str(scope.patient_id)
        fetched = await client.get(patient_path + "/indexes/" + manifest["index_id"])
        assert fetched.status_code == 200 and fetched.json() == manifest
        query = {"index_id": manifest["index_id"], "query": "SYNTHETIC test", "top_k": 2}
        result = await client.post(patient_path + "/search", json=query)
        assert result.status_code == 200
        assert len(result.json()["matches"]) == 2
        assert result.json()["score_kind"] == "cosine_similarity_not_clinical_probability"
        assert result.json()["review_status"] == "pending_clinician_review"
        calls = provider.calls
        denied = await client.post(
            patient_path + "/search",
            json=query,
            headers={"X-Patient-Scope": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
        )
        assert denied.status_code == 403 and provider.calls == calls
        assert (
            await client.post(patient_path + "/search", json={**query, "top_k": 100})
        ).status_code == 422
        assert (
            await client.post(patient_path + "/search", json={**query, "query": " "})
        ).status_code == 422
        reference = reference_request()
        response = await client.post(
            "/api/v1/embeddings/reference/documents", json=reference.model_dump(mode="json")
        )
        assert response.status_code == 200 and response.json()["chunk_count"] == 2
        ref_scope = {
            "kind": "reference",
            "corpus_id": reference.corpus_id,
            "corpus_version": reference.corpus_version,
        }
        reference_index = await client.post("/api/v1/embeddings/reference/indexes", json=ref_scope)
        assert reference_index.status_code == 200
        ref_id = reference_index.json()["manifest"]["index_id"]
        assert (
            await client.post(patient_path + "/search", json={**query, "index_id": ref_id})
        ).status_code == 404
        reference_path = (
            f"/api/v1/embeddings/reference/{reference.corpus_id}/{reference.corpus_version}"
        )
        assert (await client.post(reference_path + "/search", json=query)).status_code == 404
        assert (
            await client.post(reference_path + "/search", json={**query, "index_id": ref_id})
        ).status_code == 200
        bad_license = reference.model_dump(mode="json")
        bad_license["documents"][0]["license"] = "unknown-license"
        assert (
            await client.post("/api/v1/embeddings/reference/documents", json=bad_license)
        ).status_code == 422
    logs = capsys.readouterr().err
    assert "/patients/{patient_id}/embeddings/indexes" in logs
    assert str(scope.patient_id) not in logs and manifest["index_id"] not in logs
    assert "SYNTHETIC test" not in logs
    engine.dispose()


async def test_missing_weights_api_is_503_without_persisted_success(tmp_path: Path) -> None:
    engine, scope = make_engine(tmp_path)
    missing = SentenceTransformerProvider(EmbeddingModelSpec(), tmp_path / "missing")
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'embedding.db'}",
        embedding_index_root=tmp_path / "indexes",
    )
    app = create_app(
        settings, neo4j_connectivity=AvailableConnectivity(), embedding_provider=missing
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        response = await client.post(f"/api/v1/patients/{scope.patient_id}/embeddings/indexes")
        assert response.status_code == 503
        assert "SYNTHETIC NOTE" not in response.text
        assert (await client.get("/api/v1/embeddings/status")).json()["status"] == "unavailable"
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(EmbeddingIndexRecord)) == 0
    engine.dispose()
