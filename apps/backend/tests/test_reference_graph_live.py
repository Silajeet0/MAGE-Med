"""Actual isolated Neo4j + real NLM corpus; no synthetic reference relationships."""

import json
import os
import shutil
from pathlib import Path
from uuid import uuid4

import pytest
from embedding_helpers import UnitProvider, make_engine
from mage_med_backend.config import Settings
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import FhirImportService
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.service import ReferenceCorpusService, corpus_key
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_knowledge_graph import GraphScopeError, create_neo4j_driver
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from sqlalchemy import text
from test_reference_corpus import CORPUS

pytestmark = pytest.mark.neo4j_smoke


@pytest.fixture
def live_reference(tmp_path):
    if (
        os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1"
        or os.getenv("MAGE_MED_REFERENCE_TEST_GRAPH") != "1"
    ):
        pytest.skip("not run: explicit isolated reference graph opt-in required")
    settings = Settings()
    engine, first = make_engine(tmp_path, dataset_id="reference-live-" + str(uuid4()))
    payload = (
        Path("data/synthetic/fhir/r4/synthetic_patient_bundle.json")
        .read_bytes()
        .replace(b"3a00db93-1f84-5801-b358-bf9b46340c8d", str(uuid4()).encode())
    )
    second = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        payload,
        original_filename="synthetic-second.json",
        source_locator="synthetic://reference-isolation/second",
        dataset_id="reference-second-" + str(uuid4()),
        synthetic_seed=20261123,
    )
    other = next(r.normalized_id for r in second.resources if r.resource_type == "Patient")
    assert other != first.patient_id
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    repo = ReferenceGraphRepository(driver, database=settings.neo4j_database)
    for p in (first.patient_id, other):
        GraphSyncService(engine, repo).synchronize(patient_id=p)
    # UnitProvider is never asked for vectors here; actual CPU/index acceptance is R2.
    corpus = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "indexes")
    )
    corpus.import_package(CORPUS)
    yield engine, first.patient_id, other, corpus, ReferenceGraphService(corpus, repo), driver
    driver.close()
    engine.dispose()


def test_real_reference_projection_rebuild_paths_patient_isolation_and_existing_reads(
    live_reference, tmp_path
):
    engine, patient, other, _corpus, service, driver = live_reference
    original = RetrievalStore(engine).snapshot(patient).fingerprint
    before = service.repository.get_graph_json(patient)
    one = service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    assert one.nodes == 97 and one.patient_bridges > 0
    paths = service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0", limit=100)
    assert paths and all(p.patient_id == patient for p in paths)
    assert any("hemoglobin-a1c" in str(p.source_url) for p in paths)
    assert all(p.review_required for p in paths)
    after = service.repository.get_graph_json(patient)
    assert {n["id"]: n for n in after["nodes"]} == {n["id"]: n for n in before["nodes"]}
    assert {r["id"]: r for r in after["links"]} == {r["id"]: r for r in before["links"]}
    second_report = service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=other)
    second_paths = service.cross_tier_paths(other, "medlineplus-diabetes", "1.0.0")
    assert second_paths and all(p.patient_id == other for p in second_paths)
    assert service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0", limit=100) == paths
    service.synchronize_reference("medlineplus-diabetes", "1.0.0")
    assert service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0", limit=100) == paths
    again = service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    assert again == one
    rows = service.repository.reference_paths(
        patient, corpus_key("medlineplus-diabetes", "1.0.0"), limit=100
    )
    kinds = {row["nodes"][-5]["id"]: row["nodes"][-5]["kind"] for row in rows}
    example = next(
        p
        for p in paths
        if "hemoglobin-a1c" in str(p.source_url)
        and kinds[str(p.assertion_id)] in {"Observation", "ClinicalNote"}
    )
    assert all(n.get("patient_id") in (None, str(patient)) for row in rows for n in row["nodes"])
    counts = driver.execute_query(
        "MATCH (n:GraphEntity {reference_scope:$scope}) RETURN n.kind AS kind,count(*) AS count",
        scope=str(corpus_key("medlineplus-diabetes", "1.0.0")),
        database_=service.repository._database,
    )
    assert sum(r["count"] for r in counts.records) == 97
    edges = driver.execute_query(
        "MATCH ()-[r]->() WHERE r.reference_scope=$scope "
        "AND (r.patient_id IS NULL OR r.patient_id IN $patients) "
        "RETURN count(r) AS count,count(DISTINCT r.id) AS distinct_count",
        scope=str(corpus_key("medlineplus-diabetes", "1.0.0")),
        patients=[str(patient), str(other)],
        database_=service.repository._database,
    ).records[0]
    assert (
        edges["count"]
        == edges["distinct_count"]
        == one.relationships + one.patient_bridges + second_report.patient_bridges
    )
    assert RetrievalStore(engine).snapshot(patient).fingerprint == original
    report = {
        "status": "run",
        "reference_data": "actual_NLM_medical_test_text_not_synthetic",
        "reference_nodes_by_kind": {r["kind"]: r["count"] for r in counts.records},
        "projection": one.model_dump(mode="json"),
        "actual_scoped_relationships_including_two_patients": edges["count"],
        "verified_paths": len(paths),
        "example": example.model_dump(mode="json"),
        "path_kinds": next(
            [n["kind"] for n in row["nodes"]]
            for row in rows
            if row["nodes"][-5]["id"] == str(example.assertion_id)
        ),
        "rebuild_consistent": True,
        "other_patient_bridges_preserved": True,
        "patient_only_graph_view_unchanged": True,
        "patient_source_fingerprint_unchanged": True,
    }
    (tmp_path / "reference-graph-r3-report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )


def test_stale_graph_source_rejection_and_other_corpus_version_preservation(
    live_reference, tmp_path
):
    engine, patient, other, corpus, service, driver = live_reference
    service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    driver.execute_query(
        "MATCH (n:EvidenceDocument {reference_scope:$scope}) SET n.title='tampered graph title'",
        scope=str(corpus_key("medlineplus-diabetes", "1.0.0")),
        database_=service.repository._database,
    )
    with pytest.raises(CorpusError, match="stale"):
        service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0")
    service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    before = service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0")
    copied = tmp_path / "next-version"
    shutil.copytree(CORPUS.parent, copied)
    manifest = json.loads((copied / "manifest.json").read_text(encoding="utf-8"))
    manifest["corpus_version"] = "1.0.1"
    (copied / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    corpus.import_package(copied / "manifest.json")
    service.synchronize_reference("medlineplus-diabetes", "1.0.1", patient_id=other)
    assert service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0") == before
    projection = service._projection(corpus.load("medlineplus-diabetes", "1.0.0"), patient)
    bridge = next(iter(projection.bridges.values())).model_copy(update={"patient_id": other})
    with pytest.raises(GraphScopeError):
        service.repository.upsert_relationship(bridge)
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE reference_documents SET original_text='corrupted source' "
                "WHERE corpus_version='1.0.0' AND source_id='hba1c'"
            )
        )
    with pytest.raises(CorpusError, match="stale_reference_document"):
        service.cross_tier_paths(patient, "medlineplus-diabetes", "1.0.0")


@pytest.mark.embedding_model
def test_patient_retrieval_modes_are_unchanged_after_real_reference_install(
    live_reference, tmp_path
):
    from mage_med_backend.embeddings import create_embedding_provider
    from mage_med_backend.retrieval.service import RetrievalService
    from mage_med_contracts.embeddings import EmbeddingScope
    from mage_med_contracts.retrieval import RetrievalRequest

    if os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1":
        pytest.skip("not run: genuine cached embedding gate required")
    engine, patient, _, _, service, _ = live_reference
    settings = Settings()
    embedding = EmbeddingService(
        engine, create_embedding_provider(settings), tmp_path / "real-index"
    )
    embedding.build(EmbeddingScope(kind="patient", patient_id=patient))
    retrieval = RetrievalService(RetrievalStore(engine), embedding, service.repository)
    requests = [
        RetrievalRequest(query="4548-4 HbA1c", mode=mode)
        for mode in ("vector_only", "graph_only", "hybrid")
    ]
    before = [retrieval.retrieve(patient, request) for request in requests]
    service.synchronize_reference("medlineplus-diabetes", "1.0.0", patient_id=patient)
    after = [retrieval.retrieve(patient, request) for request in requests]
    for original, current in zip(before, after, strict=True):
        assert current.status == original.status == "available"
        assert current.stale == original.stale == []
        assert [e.evidence_id for e in current.results] == [e.evidence_id for e in original.results]
        assert all(e.patient_id == patient for e in current.results)
