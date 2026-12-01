"""Real Neo4j + cached transformer + FAISS + SQLite comparison; never downloads."""

import json
import os

import pytest
from embedding_helpers import make_engine
from mage_med_backend.config import Settings
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.retrieval.service import RetrievalService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts.retrieval import RetrievalRequest
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver

pytestmark = [pytest.mark.neo4j_smoke, pytest.mark.embedding_model]


def test_real_hybrid_retrieval_and_baselines_are_scoped_temporal_and_source_verified(tmp_path):
    if (
        os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1"
        or os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1"
    ):
        pytest.skip("not run: explicitly enable both real Neo4j and cached-model acceptance")
    settings = Settings()
    provider = create_embedding_provider(settings)
    if provider.status().status == "unavailable":
        pytest.fail("blocked: real GraphRAG acceptance requires explicitly cached weights")
    engine, scope = make_engine(tmp_path, dataset_id="graphrag-live-acceptance")
    # Another imported patient shares codes/terms but must never enter the first patient's results.
    from pathlib import Path

    from mage_med_backend.importing import FhirImportService

    other = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        Path("data/synthetic/fhir/r4/synthetic_patient_bundle.json")
        .read_bytes()
        .replace(
            b"3a00db93-1f84-5801-b358-bf9b46340c8d",
            b"8f0b118e-33ce-4f45-a99c-189a645c2eb7",
        ),
        original_filename="synthetic.json",
        source_locator="fixture://other-synthetic.json",
        dataset_id="graphrag-other-patient",
        synthetic_seed=20261123,
    )
    other_id = next(
        item.normalized_id for item in other.resources if item.resource_type == "Patient"
    )
    from uuid import UUID

    assert isinstance(scope.patient_id, UUID) and isinstance(other_id, UUID)
    assert scope.patient_id != other_id
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=settings.neo4j_timeout_seconds,
    )
    repository = Neo4jGraphRepository(driver, database=settings.neo4j_database)
    try:
        for patient_id in (scope.patient_id, other_id):
            GraphSyncService(engine, repository).synchronize(patient_id=patient_id)
        embeddings = EmbeddingService(engine, provider, tmp_path / "indexes")
        index = embeddings.build(scope)
        service = RetrievalService(RetrievalStore(engine), embeddings, repository)
        reports = {}
        for mode in ("vector_only", "graph_only", "hybrid"):
            request = RetrievalRequest(
                query="4548-4 HbA1c penicillin",
                mode=mode,
                date_from="2026-01-15",
                date_to="2026-01-15",
                limits={"top_k": 30, "graph": 200},
            )
            result = service.retrieve(scope.patient_id, request)
            assert result.status == "available", result.model_dump_json()
            assert result.results and result.rejected_graph_paths == 0
            assert all(
                item.patient_id == scope.patient_id and item.patient_id != other_id
                for item in result.results
            )
            assert all(
                item.timestamp is not None and str(item.timestamp).startswith("2026-01-15")
                for item in result.results
            )
            assert all(item.source.source_verified for item in result.results)
            assert all(
                edge.patient_id == scope.patient_id
                for item in result.results
                for edge in item.graph_relationships
            )
            if mode == "hybrid":
                assert any(item.content for item in result.results)
                assert any(item.structured_fact for item in result.results)
                assert any(item.graph_relationships for item in result.results)
                assert {part.method for item in result.results for part in item.contributions} == {
                    "structured",
                    "keyword",
                    "vector",
                    "graph",
                }
            reports[mode] = {
                "status": result.status,
                "evidence_ids": [str(item.evidence_id) for item in result.results],
                "count": len(result.results),
                "elapsed_ms": result.elapsed_ms,
                "methods": [item.model_dump() for item in result.methods],
            }
        (tmp_path / "graphrag-comparison.json").write_text(
            json.dumps(
                {
                    "pipeline_version": "patient-graphrag-1.0.0",
                    "model": index.manifest.model.model_dump(mode="json"),
                    "comparisons": reports,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    finally:
        for patient_id in (scope.patient_id, other_id):
            driver.execute_query(
                "MATCH (n:TemporalPatientTier {patient_id: $patient_id}) DETACH DELETE n",
                parameters_={"patient_id": str(patient_id)},
                database_=settings.neo4j_database,
            )
        driver.close()
        engine.dispose()
