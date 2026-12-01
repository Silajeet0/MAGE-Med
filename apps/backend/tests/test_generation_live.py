"""Genuine local LLM + GraphRAG API acceptance. No downloads or simulated providers."""

import json
import os

import pytest
from embedding_helpers import make_engine
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.generation import create_llm_provider
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.main import create_app
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.ollama_smoke,
    pytest.mark.neo4j_smoke,
    pytest.mark.embedding_model,
]


def assert_supplied_values(selected, original):
    if isinstance(selected, dict):
        for key, value in selected.items():
            assert key in original
            assert_supplied_values(value, original[key])
    elif isinstance(selected, list):
        assert len(selected) == len(original)
        for value, source_value in zip(selected, original, strict=True):
            assert_supplied_values(value, source_value)
    else:
        assert selected == original


async def test_real_local_llm_synthesizes_valid_source_referenced_synthetic_case(tmp_path):
    if any(
        os.getenv(key) != "1"
        for key in (
            "MAGE_MED_RUN_OLLAMA_SMOKE",
            "MAGE_MED_RUN_NEO4J_SMOKE",
            "MAGE_MED_RUN_EMBEDDING_MODEL",
        )
    ):
        pytest.skip("not run: enable real Ollama, Neo4j and cached embedding model gates")
    engine, scope = make_engine(tmp_path, dataset_id="synthesis-live-acceptance")
    settings = Settings(
        database_url=str(engine.url), embedding_index_root=tmp_path / "indexes", llm_max_evidence=2
    )
    provider = create_llm_provider(settings)
    status = await provider.availability()
    assert status.status == "available", f"blocked: real LLM unavailable: {status.error_code}"
    embedding = create_embedding_provider(settings)
    assert embedding.status().status != "unavailable", "blocked: explicitly cached weights required"
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=settings.neo4j_timeout_seconds,
    )
    repository = Neo4jGraphRepository(driver, database=settings.neo4j_database)
    try:
        GraphSyncService(engine, repository).synchronize(patient_id=scope.patient_id)
        EmbeddingService(engine, embedding, settings.embedding_index_root).build(scope)
        app = create_app(
            settings,
            embedding_provider=embedding,
            retrieval_graph=repository,
            llm_provider=provider,
        )
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver", timeout=300
            ) as client,
        ):
            response = await client.post(
                f"/api/v1/patients/{scope.patient_id}/synthesis",
                json={
                    "retrieval": {
                        "query": "4548-4 HbA1c penicillin",
                        "mode": "hybrid",
                        "date_from": "2026-01-15",
                        "date_to": "2026-01-15",
                    }
                },
            )
        assert response.status_code == 200, response.text
        result = response.json()
        synthesis = result["synthesis"]
        assert result["verification_report"]["reference_integrity"] == "passed"
        assert result["verification_report"]["factual_entailment"] == "requires_human_review"
        assert (
            result["model_info"]["provider"] == "ollama"
            and result["model_info"]["model"] == settings.llm_model
        )
        assert result["model_info"]["digest"] == status.model_info.digest
        assert result["synthetic"] and result["retrieval_status"] == "available"
        assert result["review_status"] == synthesis["review_status"] == "pending_clinician_review"
        assert synthesis["review_required"] is True
        assert result["metrics"]["prompt_tokens"] > 0 and result["metrics"]["completion_tokens"] > 0
        assert all(item["is_diagnosis"] is False for item in synthesis["candidate_explanations"])
        assert set(synthesis["supporting_evidence_ids"]) <= set(result["context_evidence_ids"])
        sources = {item["evidence_id"]: item for item in result["evidence"]}
        used_modalities = set()
        for claim in synthesis["patient_summary"] + synthesis["relevant_observations"]:
            evidence = sources[claim["evidence_id"]]
            used_modalities.add(evidence["modality"])
            if evidence["content"] is not None:
                assert claim["quote"] in evidence["content"]
            else:
                values = json.loads(claim["quote"])
                assert_supplied_values(values, evidence["structured_fact"])
        assert used_modalities == {"structured_clinical_data", "unstructured_clinical_text"}
        report = {
            key: result[key]
            for key in (
                "run_id",
                "model_info",
                "parameters",
                "prompt_version",
                "prompt_sha256",
                "output_schema_sha256",
                "context_sha256",
                "context_bytes",
                "context_evidence_ids",
                "metrics",
                "review_status",
            )
        }
        report["grounding_verification"] = "passed"
        (tmp_path / "synthesis-live-report.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
    finally:
        driver.execute_query(
            "MATCH (n:TemporalPatientTier {patient_id: $patient_id}) DETACH DELETE n",
            parameters_={"patient_id": str(scope.patient_id)},
            database_=settings.neo4j_database,
        )
        driver.close()
        engine.dispose()
