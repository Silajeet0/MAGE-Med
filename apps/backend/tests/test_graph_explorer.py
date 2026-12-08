"""Bounded inspection contracts plus actual isolated Neo4j and real account gates."""

import json
from datetime import UTC, datetime
from uuid import UUID

import pytest
from embedding_helpers import UnitProvider
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.graph_explorer import _view_order
from mage_med_backend.main import create_app
from mage_med_contracts import AssertionType
from mage_med_contracts.graph_explorer import ExplorerPath, GraphExploreRequest
from mage_med_knowledge_graph import GraphNode, NodeKind
from pydantic import ValidationError
from test_reference_graph_live import live_reference as _live_reference

live_reference = _live_reference


def test_large_patient_view_keeps_saved_reference_path_inside_the_same_budget():
    patient = UUID(int=1)
    nodes = {
        UUID(int=i): GraphNode(
            id=UUID(int=i),
            kind=NodeKind.PATIENT if i == 1 else NodeKind.OBSERVATION,
            patient_id=patient,
            source_artifact_id=UUID(int=500),
            provenance_id=UUID(int=501),
            imported_at=datetime(2026, 12, 8, tzinfo=UTC),
            assertion_type=AssertionType.OBSERVED,
        )
        for i in range(1, 201)
    }
    for i, kind in [(301, NodeKind.EVIDENCE_CHUNK), (302, NodeKind.EVIDENCE_DOCUMENT)]:
        nodes[UUID(int=i)] = GraphNode(
            id=UUID(int=i),
            kind=kind,
            source_artifact_id=UUID(int=502),
            provenance_id=UUID(int=503),
            imported_at=datetime(2026, 12, 8, tzinfo=UTC),
            assertion_type=AssertionType.OBSERVED,
        )
    path = ExplorerPath(
        id="synthetic-saved-path",
        evidence_id="ref:synthetic",
        basis="reference_retrieval",
        node_ids=[UUID(int=301), UUID(int=302)],
        edge_ids=[UUID(int=504)],
    )
    ordered = _view_order(nodes, [path], None)
    assert len(ordered[:80]) == 80
    assert ordered[0] == patient
    assert set(path.node_ids) <= set(ordered[:80])
    assert all(key in nodes for key in ordered)
    assert _view_order(nodes, [path], UUID(int=200))[0] == UUID(int=200)
    del nodes[UUID(int=302)]  # An excluded/unauthorized endpoint cannot reappear.
    filtered = _view_order(nodes, [path], None)
    assert UUID(int=302) not in filtered
    assert UUID(int=301) not in filtered[:80]


@pytest.mark.parametrize(
    "payload",
    [
        {"limit": 201},
        {"limit": True},
        {"hops": 3},
        {"date_from": "2026-12-03", "date_to": "2020-01-01"},
        {"tiers": ["not-a-tier"]},
        {"relationships": ["MATCH (n) DELETE n"]},
    ],
)
def test_explorer_rejects_unbounded_or_ambiguous_queries(payload):
    with pytest.raises(ValidationError):
        GraphExploreRequest(**payload)


@pytest.mark.neo4j_smoke
@pytest.mark.anyio
async def test_actual_explorer_cross_tier_filters_sources_and_account_isolation(live_reference):
    engine, patient, other, _corpus, reference, _driver = live_reference
    reference.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    app = create_app(
        Settings(database_url=str(engine.url), runtime_tracking_enabled=False),
        embedding_provider=UnitProvider(),
        retrieval_graph=reference.repository,
    )
    auth = app.state.auth_service
    auth.create_user("graph-explorer-reader", "synthetic-graph-password", "Clinician", [patient])
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", trust_env=False
    ) as http:
        login = await http.post(
            "/api/v1/auth/login",
            json={"username": "graph-explorer-reader", "password": "synthetic-graph-password"},
        )
        assert login.status_code == 200
        headers = {
            "Authorization": "Bearer " + login.json()["access_token"],
            "X-Patient-Scope": str(patient),
        }
        path = f"/api/v1/patients/{patient}/graph/explore"
        response = await http.post(path, headers=headers, json={"limit": 200})
        assert response.status_code == 200, response.text
        graph = response.json()
        assert graph["status"] == "available" and graph["paths"]
        assert len({n["tier"] for n in graph["nodes"]}) == 3
        assert all(n["kind"] not in {"Hypothesis", "InferenceRun"} for n in graph["nodes"])
        assert str(other) not in json.dumps(graph)
        ids = {n["id"] for n in graph["nodes"]}
        edges = {e["id"] for e in graph["edges"]}
        assert all(
            set(p["node_ids"]) <= ids and set(p["edge_ids"]) <= edges for p in graph["paths"]
        )
        assert all(not e["causal"] for e in graph["edges"])
        assert any(
            n["kind"] == "EvidenceChunk" and n["properties"].get("text") for n in graph["nodes"]
        )
        node = next(n for n in graph["nodes"] if n["kind"] == "Observation")
        source = await http.get(
            f"/api/v1/sources/{node['patient_source_id']}?patient_id={patient}&include_content=true",
            headers=headers,
        )
        assert source.status_code == 200 and source.json()["raw_content"]
        center = node["id"]
        narrowed = await http.post(
            path, headers=headers, json={"limit": 1, "center": center, "hops": 1}
        )
        assert narrowed.status_code == 200 and len(narrowed.json()["nodes"]) == 1
        assert center in {n["id"] for n in narrowed.json()["nodes"]}
        tier = await http.post(path, headers=headers, json={"tiers": ["biomedical_concepts"]})
        assert tier.status_code == 200 and all(
            n["tier"] == "biomedical_concepts" for n in tier.json()["nodes"]
        )
        relation = await http.post(
            path, headers=headers, json={"relationships": ["MAPS_TO"], "include_reference": False}
        )
        assert relation.status_code == 200 and all(
            e["relationship_type"] == "MAPS_TO" for e in relation.json()["edges"]
        )
        window = await http.post(
            path, headers=headers, json={"date_from": "1900-01-01", "date_to": "1900-01-02"}
        )
        assert window.status_code == 200 and not any(
            n["kind"] == "Observation" for n in window.json()["nodes"]
        )
        encounter = next(n["id"] for n in graph["nodes"] if n["kind"] == "Encounter")
        scoped = await http.post(path, headers=headers, json={"encounter_id": encounter})
        assert scoped.status_code == 200
        denied = await http.post(
            f"/api/v1/patients/{other}/graph/explore",
            headers={**headers, "X-Patient-Scope": str(other)},
            json={},
        )
        assert denied.status_code == 403
        foreign = await http.post(path, headers=headers, json={"center": str(other)})
        assert foreign.status_code == 404
        assert (await http.post(path, json={})).status_code == 401
        assert (
            await http.post(path, headers=headers, json={"corpus_id": "ungranted"})
        ).status_code == 403
        assert (await http.post(path, headers=headers, json={"limit": 201})).status_code == 422


@pytest.mark.neo4j_smoke
@pytest.mark.anyio
async def test_explorer_stale_graph_and_missing_reference_are_explicit(live_reference):
    engine, patient, _, _corpus, reference, driver = live_reference
    app = create_app(
        Settings(database_url=str(engine.url), runtime_tracking_enabled=False),
        embedding_provider=UnitProvider(),
        retrieval_graph=reference.repository,
    )
    service = app.state.graph_explorer_service
    # The corpus exists, but its graph was not projected by this fixture.
    # A stale previous public projection still cannot invent this patient's bridges.
    graph = service.explore(patient, GraphExploreRequest(include_reference=False))
    assert graph.nodes
    from sqlalchemy import text

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM reference_relationships"))
        connection.execute(text("DELETE FROM reference_concepts"))
        connection.execute(text("DELETE FROM reference_corpora"))
    missing = service.explore(patient, GraphExploreRequest())
    assert missing.status == "degraded"
    assert not any(n.kind == "EvidenceChunk" for n in missing.nodes)
    observed = next(n.id for n in graph.nodes if n.kind == "Observation")
    driver.execute_query(
        "MATCH (n:Observation {id:$id}) SET n.value_quantity=$value",
        id=str(observed),
        value="deliberate-stale-test",
        database_=reference.repository._database,
    )
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        service.explore(patient, GraphExploreRequest(include_reference=False))
    assert error.value.status_code == 409

    service.graph = None
    with pytest.raises(HTTPException) as unavailable:
        service.explore(patient, GraphExploreRequest(include_reference=False))
    assert unavailable.value.status_code == 503
