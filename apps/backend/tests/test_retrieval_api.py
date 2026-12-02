from uuid import UUID

import pytest
from embedding_helpers import UnitProvider, make_engine
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app
from retrieval_helpers import UnitGraph

from conftest import AvailableConnectivity

pytestmark = pytest.mark.anyio


async def test_retrieval_api_source_links_patient_scope_validation_and_degradation(
    tmp_path, capsys
):
    engine, scope = make_engine(tmp_path)
    provider, graph = UnitProvider(), UnitGraph(engine)
    app = create_app(
        Settings(database_url=str(engine.url), embedding_index_root=tmp_path / "indexes"),
        neo4j_connectivity=AvailableConnectivity(),
        embedding_provider=provider,
        retrieval_graph=graph,
    )
    path = f"/api/v1/patients/{scope.patient_id}/retrieval"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        assert (
            await client.post(f"/api/v1/patients/{scope.patient_id}/embeddings/indexes")
        ).status_code == 200
        result = await client.post(path, json={"query": "4548-4 penicillin"})
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["status"] == "available" and body["review_status"] == "pending_clinician_review"
        assert "answer" not in body and body["results"]
        for item in body["results"]:
            source = item["source"]
            provenance = await client.get(source["provenance_href"])
            assert provenance.status_code == 200
            if item["content"]:
                content = await client.get(source["content_href"])
                assert content.status_code == 200 and content.json()["text"] == item["content"]
        calls = graph.calls, provider.calls
        denied = await client.post(
            path, json={"query": "4548-4"}, headers={"X-Patient-Scope": str(UUID(int=99))}
        )
        assert denied.status_code == 403 and calls == (graph.calls, provider.calls)
        assert (await client.post(path, json={"query": "", "mode": "hybrid"})).status_code == 422
        assert (
            await client.post(path, json={"query": "x", "limits": {"graph_hops": 3}})
        ).status_code == 422
        assert (
            await client.post(
                path, json={"query": "x", "date_from": "2027-01-01", "date_to": "2026-01-01"}
            )
        ).status_code == 422
        assert (
            await client.post(f"/api/v1/patients/{UUID(int=99)}/retrieval", json={"query": "x"})
        ).status_code == 404
        graph.unavailable = True
        unavailable = await client.post(path, json={"query": "4548-4", "mode": "graph_only"})
        assert unavailable.status_code == 503 and unavailable.json()["status"] == "unavailable"
    logs = capsys.readouterr().err
    assert "/patients/{patient_id}/retrieval" in logs
    assert str(scope.patient_id) not in logs and "4548-4 penicillin" not in logs
    engine.dispose()
