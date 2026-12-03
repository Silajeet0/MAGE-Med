"""Real corpus transactions and isolated FAISS acceptance, never model stand-ins for live gates."""

import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from embedding_helpers import UnitProvider, make_engine
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.reference.service import ReferenceCorpusService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingScope, EmbeddingSearchRequest
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_retrieval.embedding import SentenceTransformerProvider
from sqlalchemy import event, text

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "data/reference/medlineplus-diabetes/1.0.0/manifest.json"


def empty_engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'references.sqlite'}"
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_sqlite_engine(url)


def test_atomic_real_document_import_repeat_and_restart_preserve_patient_data(tmp_path):
    engine, patient = make_engine(tmp_path)
    before = RetrievalStore(engine).snapshot(patient.patient_id).fingerprint
    service = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "indexes")
    )
    first = service.import_package(CORPUS)
    assert first.documents == 5 and first.chunks > 5 and first.concepts == 38
    assert first.relationships == 4 and not first.reused
    assert service.import_package(CORPUS).reused
    snapshot = ReferenceCorpusService(engine, service.embeddings).load(
        first.corpus_id, first.corpus_version
    )
    assert len(snapshot.chunks) == first.chunks
    assert all(d.synthetic is False for d in snapshot.package.manifest.documents)
    assert RetrievalStore(engine).snapshot(patient.patient_id).fingerprint == before
    engine.dispose()


def test_catalog_failure_rolls_back_documents_chunks_and_metadata(tmp_path):
    engine = empty_engine(tmp_path)
    service = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "indexes")
    )

    def fail(conn, cursor, statement, parameters, context, many):
        if statement.startswith("INSERT INTO reference_concepts"):
            raise RuntimeError("test-only-catalog-write-failure")

    event.listen(engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError):
            service.import_package(CORPUS)
    finally:
        event.remove(engine, "before_cursor_execute", fail)
    with engine.connect() as connection:
        for table in (
            "reference_documents",
            "reference_chunks",
            "reference_corpora",
            "reference_concepts",
            "reference_relationships",
        ):
            assert connection.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
    engine.dispose()


def test_version_conflict_and_stale_reference_detection(tmp_path):
    import shutil

    engine = empty_engine(tmp_path)
    service = ReferenceCorpusService(
        engine, EmbeddingService(engine, UnitProvider(), tmp_path / "indexes")
    )
    service.import_package(CORPUS)
    copied = tmp_path / "corpus"
    shutil.copytree(CORPUS.parent, copied)
    manifest = json.loads((copied / "manifest.json").read_text(encoding="utf-8"))
    manifest["title"] += " altered"
    (copied / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(CorpusError, match="corpus_version_conflict"):
        service.import_package(copied / "manifest.json")
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE reference_documents SET original_text='changed source' "
                "WHERE source_id='hba1c'"
            )
        )
    with pytest.raises(CorpusError, match="stale_reference_document"):
        service.load("medlineplus-diabetes", "1.0.0")
    engine.dispose()


@pytest.mark.embedding_model
def test_genuine_corpus_embeddings_reload_and_retrieve_real_external_source(tmp_path):
    if os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1":
        pytest.skip("not run: cached pretrained model requires explicit live gate")
    engine = empty_engine(tmp_path)
    provider = SentenceTransformerProvider(EmbeddingModelSpec(), Settings().embedding_cache_root)
    assert provider.status().status != "unavailable", "blocked: missing cached model"
    embedding = EmbeddingService(engine, provider, tmp_path / "indexes")
    service = ReferenceCorpusService(engine, embedding)
    imported = service.import_package(CORPUS)
    scope = EmbeddingScope(
        kind="reference", corpus_id=imported.corpus_id, corpus_version=imported.corpus_version
    )
    built = embedding.build(scope)
    assert built.manifest.vector_count == imported.chunks
    assert embedding.build(scope).reused
    loaded = EmbeddingService(engine, provider, tmp_path / "indexes")
    response = loaded.search(
        scope,
        EmbeddingSearchRequest(
            index_id=built.manifest.index_id,
            query="HbA1c average blood glucose over the past three months",
            top_k=3,
        ),
    )
    assert all(
        m.source.source_kind == "evidence_document" and not m.source.synthetic
        for m in response.matches
    )
    assert "hemoglobin-a1c" in response.matches[0].source.source_locator
    assert all(
        m.text and m.source.original_end_offset > m.source.original_start_offset
        for m in response.matches
    )
    report = {
        "status": "run",
        "test_doubles": False,
        "documents": imported.documents,
        "chunks": imported.chunks,
        "concepts": imported.concepts,
        "source_supported_associations": imported.relationships,
        "model": built.manifest.model.model_dump(mode="json"),
        "reference_index_sha256": built.manifest.faiss_sha256,
        "inference_ms": built.manifest.inference_ms,
        "reload_semantic_query": "passed",
        "patient_source_mutation": False,
    }
    (tmp_path / "reference-corpus-r2-report.json").write_text(json.dumps(report, indent=2))
    engine.dispose()
