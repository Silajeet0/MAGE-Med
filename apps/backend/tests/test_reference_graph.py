"""Projection semantics and service authorization without pretending to run Neo4j."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from embedding_helpers import UnitProvider, make_engine
from fastapi import HTTPException
from mage_med_backend.auth import AuthService, principal_context
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.service import ReferenceCorpusService, corpus_key
from mage_med_contracts import VerificationStatus
from mage_med_knowledge_graph import GraphScopeError, NodeKind, RelationKind
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from test_reference_corpus import CORPUS


def setup_service(tmp_path):
    engine, scope = make_engine(tmp_path)
    corpus = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "indexes")
    )
    corpus.import_package(CORPUS)
    repository = ReferenceGraphRepository(Mock(), database="neo4j")
    return engine, scope, corpus, ReferenceGraphService(corpus, repository)


def test_reference_projection_preserves_categories_exact_sources_and_patient_scope(tmp_path):
    engine, scope, corpus, service = setup_service(tmp_path)
    snapshot = corpus.load("medlineplus-diabetes", "1.0.0")
    projection = service._projection(snapshot, scope.patient_id)
    assert len(projection.nodes) == 97
    assert sum(n.kind == NodeKind.CLINICAL_CONCEPT for n in projection.nodes.values()) == 38
    assert all(n.patient_id is None for n in projection.nodes.values())
    assert all(
        n.verification_status == VerificationStatus.UNVERIFIED for n in projection.nodes.values()
    )
    associations = [
        r for r in projection.relationships.values() if r.kind == RelationKind.ASSOCIATED_WITH
    ]
    assert len(associations) == 4
    for edge in associations:
        assert edge.source_artifact_id and edge.properties["source_quote"]
        assert "causal" not in edge.properties  # The repository owns causal=false.
    assert projection.bridges and all(
        r.patient_id == scope.patient_id for r in projection.bridges.values()
    )
    assert all(r.properties["curation"] == "candidate" for r in projection.bridges.values())
    assert service._projection(snapshot).fingerprint == projection.fingerprint
    engine.dispose()


def test_reference_writes_and_path_reads_recheck_existing_account_permissions(tmp_path):
    engine, scope, corpus, service = setup_service(tmp_path)
    actor = AuthService(engine).create_user(
        "reference-test", "test-only-password-123", "Clinician", [scope.patient_id]
    )
    marker = principal_context.set(actor)
    try:
        with pytest.raises(HTTPException) as denied:
            corpus.import_package(CORPUS)
        assert denied.value.status_code == 403
        with pytest.raises(HTTPException):
            service.synchronize_reference(
                "medlineplus-diabetes", "1.0.0", patient_id=scope.patient_id
            )
        with pytest.raises(HTTPException):
            service.cross_tier_paths(uuid4(), "medlineplus-diabetes", "1.0.0")
    finally:
        principal_context.reset(marker)
        engine.dispose()


def test_reference_repository_rejects_patient_nodes_before_any_database_write(tmp_path):
    engine, scope, corpus, service = setup_service(tmp_path)
    graph = service._projection(corpus.load("medlineplus-diabetes", "1.0.0"))
    one = next(iter(graph.nodes.values())).model_copy(update={"patient_id": scope.patient_id})
    with pytest.raises(GraphScopeError, match="scope"):
        service.repository.replace_reference_projection(
            corpus_key("medlineplus-diabetes", "1.0.0"), [one], []
        )
    service.repository._driver.session.assert_not_called()
    engine.dispose()


def test_cross_tier_query_is_bounded_parameterized_and_has_a_patient_owned_prefix():
    driver = Mock()
    driver.execute_query.side_effect = [
        SimpleNamespace(records=[{"id": "exists"}]),
        SimpleNamespace(records=[]),
    ]
    repo = ReferenceGraphRepository(driver, database="neo4j")
    patient, scope = uuid4(), uuid4()
    assert repo.reference_paths(patient, scope, limit=10) == []
    call = driver.execute_query.call_args
    query = call.args[0]
    assert str(patient) not in query.text and str(scope) not in query.text
    assert "all(n IN nodes(prefix) WHERE n.patient_id=$patient)" in query.text
    assert "reference_scope:$scope" in query.text and query.timeout == 15
    assert call.kwargs["parameters_"]["limit"] == 10
    with pytest.raises(ValueError):
        repo.reference_paths(patient, scope, limit=501)
