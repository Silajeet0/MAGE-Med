"""Reference retrieval boundaries; isolated doubles are never live graph/model evidence."""

import json
import os
from uuid import uuid4

import pytest
from embedding_helpers import UnitProvider, make_engine
from mage_med_backend.config import Settings
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.reference.retrieval import ReferenceAccessDenied, ReferenceRetrievalService
from mage_med_backend.reference.service import ReferenceCorpusService
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingScope
from mage_med_contracts.reference_evidence import ReferenceEvidence, ReferenceRetrievalRequest
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_knowledge_graph import create_neo4j_driver
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from mage_med_retrieval.embedding import SentenceTransformerProvider
from pydantic import ValidationError
from sqlalchemy import text
from test_reference_corpus import CORPUS


@pytest.fixture
def references(tmp_path):
    engine, patient = make_engine(tmp_path)
    corpus = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "index")
    )
    corpus.import_package(CORPUS)
    service = ReferenceRetrievalService(
        corpus, None, allowed_corpora=frozenset({"medlineplus-diabetes@1.0.0"})
    )
    yield service, patient.patient_id
    engine.dispose()


def query(mode="hybrid", **kwargs):
    return ReferenceRetrievalRequest(
        corpus_id="medlineplus-diabetes",
        corpus_version="1.0.0",
        query="Hemoglobin A1C blood glucose",
        mode=mode,
        **kwargs,
    )


@pytest.mark.parametrize("field", ["top_k", "channel_limit", "graph_limit", "rrf_k"])
def test_reference_query_limits_reject_ambiguous_boolean_values(field):
    with pytest.raises(ValidationError):
        query(**{field: True})


def test_missing_channels_never_become_fake_graph_or_vector(references):
    service, _ = references
    hybrid = service.retrieve(query())
    assert hybrid.status == "degraded" and hybrid.results
    assert all(not row.graph_paths for row in hybrid.results)
    assert {c.method for r in hybrid.results for c in r.contributions} <= {"keyword", "concept"}
    for mode in ("graph_only", "vector_only"):
        response = service.retrieve(query(mode))
        assert response.status == "unavailable" and not response.results
        assert all(
            c.status == "not_run"
            for c in response.channels
            if c.method not in {"graph" if mode == "graph_only" else "vector"}
        )


def test_reference_identity_scope_metadata_resolution_and_no_patient_modality(references):
    service, patient = references
    response = service.retrieve(query())
    assert len({r.evidence_id for r in response.results}) == len(response.results)
    item = response.results[0]
    assert item.publication_date is None and item.source_updated_date
    assert item.review_required and item.evidence_type == "external_reference"
    assert service.resolve(query(), item.evidence_id).excerpt == item.excerpt
    with pytest.raises(ValidationError):
        ReferenceEvidence.model_validate({**item.model_dump(), "patient_id": patient})
    with pytest.raises(ValidationError):
        ReferenceEvidence.model_validate(
            {**item.model_dump(), "modality": "unstructured_clinical_text"}
        )
    with pytest.raises(CorpusError):
        service.resolve(query(), str(uuid4()))
    with pytest.raises(CorpusError):
        service.resolve(query(), "ref:" + str(uuid4()))
    with pytest.raises(ReferenceAccessDenied):
        service.retrieve(query().model_copy(update={"corpus_version": "not-granted"}))


def test_unknown_concepts_unsupported_query_and_stale_catalog(references):
    service, _ = references
    with pytest.raises(ValueError, match="outside_corpus"):
        service.retrieve(query(concept_ids=[uuid4()]))
    with pytest.raises(ValueError, match="no_search_terms"):
        service.retrieve(query().model_copy(update={"query": "and the or"}))
    with service.engine.begin() as connection:
        connection.execute(text("UPDATE reference_chunks SET text='corrupt'"))
    result = service.retrieve(query())
    assert result.status == "unavailable" and not result.results
    assert result.source_fingerprint is None


def test_empty_corpus_is_explicit(references):
    service, _ = references
    service.allowed_corpora = frozenset({"empty@1"})
    response = service.retrieve(
        ReferenceRetrievalRequest(corpus_id="empty", corpus_version="1", query="glucose")
    )
    assert response.status == "unavailable" and response.missing == ["reference_corpus_not_found"]


def test_unit_vector_index_is_separate_and_missing_graph_degrades(references):
    service, _ = references
    scope = EmbeddingScope(
        kind="reference", corpus_id="medlineplus-diabetes", corpus_version="1.0.0"
    )
    service.corpus.embeddings.build(scope)
    found = service.retrieve(query("vector_only"))
    assert found.status == "available" and found.results
    assert all(
        [c.method for c in r.contributions] == ["vector"] and not r.graph_paths
        for r in found.results
    )
    repeated = service.retrieve(query("vector_only"))
    assert [r.evidence_id for r in repeated.results] == [r.evidence_id for r in found.results]


@pytest.mark.neo4j_smoke
@pytest.mark.embedding_model
def test_actual_three_reference_modes_and_graph_expansion(tmp_path):
    if not all(
        os.getenv(k) == "1"
        for k in (
            "MAGE_MED_RUN_NEO4J_SMOKE",
            "MAGE_MED_REFERENCE_TEST_GRAPH",
            "MAGE_MED_RUN_EMBEDDING_MODEL",
        )
    ):
        pytest.skip("not run: opt in with isolated Neo4j and cached weights")
    settings = Settings()
    engine, _ = make_engine(tmp_path)
    provider = SentenceTransformerProvider(EmbeddingModelSpec(), settings.embedding_cache_root)
    corpus = ReferenceCorpusService(engine, EmbeddingService(engine, provider, tmp_path / "index"))
    corpus.import_package(CORPUS)
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    graph = ReferenceGraphRepository(driver, database=settings.neo4j_database)
    from mage_med_backend.reference.graph import ReferenceGraphService

    ReferenceGraphService(corpus, graph).synchronize_reference("medlineplus-diabetes", "1.0.0")
    scope = EmbeddingScope(
        kind="reference", corpus_id="medlineplus-diabetes", corpus_version="1.0.0"
    )
    corpus.embeddings.build(scope)
    service = ReferenceRetrievalService(
        corpus, graph, allowed_corpora=frozenset({"medlineplus-diabetes@1.0.0"})
    )
    output = {}
    for mode in ("vector_only", "graph_only", "hybrid"):
        result = service.retrieve(query(mode))
        assert result.status == "available" and result.results
        if mode != "vector_only":
            assert any(r.graph_paths for r in result.results)
        assert all(
            r.source_url.startswith("https://medlineplus.gov/lab-tests/") for r in result.results
        )
        output[mode] = result.model_dump(mode="json")
    expanded = service._paths(
        corpus.load("medlineplus-diabetes", "1.0.0"), result.matched_concept_ids, 500
    )
    assert any(
        e.relationship_type == "ASSOCIATED_WITH"
        for ps in expanded.values()
        for p in ps
        for e in p.edges
    )
    repeated = service.retrieve(query("hybrid"))
    assert [r.evidence_id for r in repeated.results] == [
        r["evidence_id"] for r in output["hybrid"]["results"]
    ]
    (tmp_path / "r4-real-retrieval.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    driver.close()
    engine.dispose()
