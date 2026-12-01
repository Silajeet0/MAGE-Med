from pathlib import Path
from uuid import UUID

import pytest
from embedding_helpers import make_service
from mage_med_backend.embeddings.service import EmbeddingNotFound, EmbeddingService
from mage_med_backend.persistence.models import ClinicalNoteChunkRecord, EmbeddingIndexRecord
from mage_med_contracts.embeddings import (
    EmbeddingScope,
    EmbeddingSearchRequest,
    ReferenceDocumentsRequest,
)
from mage_med_retrieval.embedding import EmbeddingUnavailable, SentenceTransformerProvider
from mage_med_retrieval.index import IndexIncompatible, IndexUnavailable
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def test_index_persistence_mapping_idempotency_and_reload(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    first = service.build(scope)
    assert not first.reused and first.manifest.vector_count >= 5
    assert provider.calls >= 3  # Exercise actual batch orchestration (isolated test double).
    calls = provider.calls
    second = service.build(scope)
    assert second.reused and second.manifest == first.manifest and provider.calls == calls
    reloaded = EmbeddingService(engine, provider, tmp_path / "indexes")
    result = reloaded.search(
        scope,
        EmbeddingSearchRequest(index_id=first.manifest.index_id, query="SYNTHETIC test", top_k=3),
    )
    assert len(result.matches) == 3
    assert result.matches[0].source.source_kind == "clinical_note_chunk"
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(EmbeddingIndexRecord)) == 1
        metadata = session.scalar(select(EmbeddingIndexRecord))
        assert metadata.manifest_json["sources"][0]["source_id"] == str(
            first.manifest.sources[0].source_id
        )
    assert "SYNTHETIC NOTE" not in next((tmp_path / "indexes").rglob("manifest.json")).read_text()
    engine.dispose()


@pytest.mark.parametrize("file_name", ["manifest.json", "index.faiss"])
def test_corrupt_artifacts_fail_closed_before_query_inference(
    tmp_path: Path, file_name: str
) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    index = service.build(scope).manifest.index_id
    target = next((tmp_path / "indexes").rglob(file_name))
    target.write_bytes(b"deliberately corrupted")
    calls = provider.calls
    with pytest.raises(IndexUnavailable):
        service.search(scope, EmbeddingSearchRequest(index_id=index, query="SYNTHETIC test"))
    assert provider.calls == calls
    rebuilt = service.build(scope, rebuild=True)
    assert rebuilt.manifest.index_id != index and not rebuilt.reused
    assert target.read_bytes() == b"deliberately corrupted"
    assert service.build(scope).manifest.index_id == rebuilt.manifest.index_id
    assert service.search(
        scope,
        EmbeddingSearchRequest(index_id=rebuilt.manifest.index_id, query="SYNTHETIC test"),
    ).matches
    engine.dispose()


def test_stale_sources_and_model_mismatch_are_rejected(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    report = service.build(scope)
    provider.spec = provider.spec.model_copy(update={"revision": "1" * 40})
    with pytest.raises(IndexIncompatible, match="model"):
        service.get_index(scope, report.manifest.index_id)
    provider.spec = report.manifest.model
    with Session(engine) as session, session.begin():
        chunk = session.scalar(select(ClinicalNoteChunkRecord))
        chunk.section = "SYNTHETIC changed structural metadata"
    with pytest.raises(IndexIncompatible, match="stale"):
        service.get_index(scope, report.manifest.index_id)
    engine.dispose()


def test_wrong_scope_cannot_load_patient_index_as_reference_or_other_patient(
    tmp_path: Path,
) -> None:
    service, engine, scope, _ = make_service(tmp_path)
    index = service.build(scope).manifest.index_id
    for wrong in (
        EmbeddingScope(kind="patient", patient_id=UUID(int=123)),
        EmbeddingScope(kind="reference", corpus_id="test", corpus_version="1"),
    ):
        with pytest.raises(EmbeddingNotFound):
            service.get_index(wrong, index)
    engine.dispose()


def test_missing_model_build_does_not_publish_fake_index_or_metadata(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    missing = SentenceTransformerProvider(provider.spec, tmp_path / "absent")
    service = EmbeddingService(engine, missing, tmp_path / "indexes")
    with pytest.raises(EmbeddingUnavailable):
        service.build(scope)
    assert not list((tmp_path / "indexes").rglob("*.faiss"))
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(EmbeddingIndexRecord)) == 0
    engine.dispose()


def test_missing_faiss_file_and_invalid_query_vector_do_not_return_results(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    manifest = service.build(scope).manifest
    import numpy as np
    from mage_med_retrieval.embedding import EmbeddingBatch

    original = provider.encode
    provider.encode = lambda texts: EmbeddingBatch(np.zeros((1, 3), dtype=np.float32), 0, 0, [1])
    with pytest.raises(IndexUnavailable, match="query embedding"):
        service.search(
            scope, EmbeddingSearchRequest(index_id=manifest.index_id, query="SYNTHETIC test")
        )
    provider.encode = original
    # This file was created only in the isolated pytest directory.
    next((tmp_path / "indexes").rglob("index.faiss")).unlink()
    with pytest.raises(IndexUnavailable, match="missing"):
        service.get_index(scope, manifest.index_id)
    engine.dispose()


def test_sqlite_manifest_corruption_is_detected_before_inference(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    manifest = service.build(scope).manifest
    with Session(engine) as session, session.begin():
        record = session.get(EmbeddingIndexRecord, str(manifest.index_id))
        record.manifest_json = {**record.manifest_json, "vector_count": 100}
    calls = provider.calls
    with pytest.raises(IndexUnavailable, match="metadata checksum"):
        service.search(
            scope, EmbeddingSearchRequest(index_id=manifest.index_id, query="SYNTHETIC test")
        )
    assert provider.calls == calls
    engine.dispose()


def test_source_mutation_during_inference_prevents_index_publication(tmp_path: Path) -> None:
    service, engine, scope, provider = make_service(tmp_path)
    original = provider.encode

    def mutate(texts):
        batch = original(texts)
        with Session(engine) as session, session.begin():
            chunk = session.scalar(select(ClinicalNoteChunkRecord))
            chunk.section = "SYNTHETIC concurrent change"
        return batch

    provider.encode = mutate
    with pytest.raises(IndexIncompatible, match="sources changed"):
        service.build(scope)
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(EmbeddingIndexRecord)) == 0
    assert not list((tmp_path / "indexes").rglob("*.faiss"))
    engine.dispose()


def reference_request():
    return ReferenceDocumentsRequest.model_validate(
        {
            "corpus_id": "synthetic-reference",
            "corpus_version": "1",
            "documents": [
                {
                    "source_id": "example",
                    "kind": "evidence_document",
                    "title": "SYNTHETIC reference fixture",
                    "publisher": "MAGE-Med test suite",
                    "source_locator": "fixture://reference/example",
                    "version": "1",
                    "license": "CC0-1.0",
                    "text": "SYNTHETIC REFERENCE TEST ONLY. This is not a clinical guideline.",
                    "synthetic": True,
                },
                {
                    "source_id": "document",
                    "kind": "document",
                    "embedding_granularity": "document",
                    "title": "SYNTHETIC document fixture",
                    "publisher": "MAGE-Med test suite",
                    "source_locator": "fixture://reference/document",
                    "version": "1",
                    "license": "CC0-1.0",
                    "text": "SYNTHETIC DOCUMENT TEST ONLY. This is a fictional source.",
                    "synthetic": True,
                },
            ],
        }
    )


def test_reference_documents_are_separate_versioned_and_source_linked(tmp_path: Path) -> None:
    service, engine, patient_scope, _ = make_service(tmp_path)
    request = reference_request()
    first = service.import_documents(request)
    assert not first.reused and service.import_documents(request).reused
    scope = EmbeddingScope(
        kind="reference", corpus_id=request.corpus_id, corpus_version=request.corpus_version
    )
    reference = service.build(scope)
    patient = service.build(patient_scope)
    assert {source.source_kind for source in reference.manifest.sources} == {
        "document",
        "evidence_document",
    }
    assert all(source.license == "CC0-1.0" for source in reference.manifest.sources)
    assert {source.source_id for source in reference.manifest.sources}.isdisjoint(
        {source.source_id for source in patient.manifest.sources}
    )
    assert (tmp_path / "indexes" / "reference").is_dir() and (
        tmp_path / "indexes" / "patient"
    ).is_dir()
    changed = request.model_dump(mode="json")
    changed["documents"][0]["text"] += " Changed content."
    with pytest.raises(IndexIncompatible, match="version conflict"):
        service.import_documents(ReferenceDocumentsRequest.model_validate(changed))
    engine.dispose()


def test_reference_identity_cannot_collide_across_delimiter_containing_ids(
    tmp_path: Path,
) -> None:
    service, engine, _, _ = make_service(tmp_path)
    first = reference_request().model_dump(mode="json")
    first["documents"] = first["documents"][:1]
    first["corpus_version"] = "a|b"
    first["documents"][0]["source_id"] = "c"
    second = reference_request().model_dump(mode="json")
    second["documents"] = second["documents"][:1]
    second["corpus_version"] = "a"
    second["documents"][0]["source_id"] = "b|c"
    left = service.import_documents(ReferenceDocumentsRequest.model_validate(first))
    right = service.import_documents(ReferenceDocumentsRequest.model_validate(second))
    assert left.document_ids != right.document_ids
    assert service.import_documents(ReferenceDocumentsRequest.model_validate(first)).reused
    engine.dispose()
