"""Genuine offline model acceptance. Opt in after explicit model caching; no downloads."""

import json
import os
import socket
from pathlib import Path

import numpy as np
import pytest
from embedding_helpers import make_engine
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingScope, EmbeddingSearchRequest
from mage_med_retrieval.embedding import SentenceTransformerProvider
from test_embeddings import reference_request

pytestmark = pytest.mark.embedding_model


@pytest.fixture(scope="module")
def real_provider():
    if os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1":
        pytest.skip("not run: explicitly cache weights then set MAGE_MED_RUN_EMBEDDING_MODEL=1")
    provider = SentenceTransformerProvider(
        EmbeddingModelSpec(),
        Path(os.getenv("MAGE_MED_EMBEDDING_CACHE_ROOT", "var/embedding_models")),
    )
    if provider.status().status == "unavailable":
        pytest.fail("blocked: requested genuine model acceptance has no cached weights")
    return provider


def test_real_cpu_vectors_are_reproducible_and_offline(
    real_provider, monkeypatch, tmp_path: Path
) -> None:
    def deny_network(*args, **kwargs):
        raise AssertionError("genuine inference must remain offline")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    texts = [
        "SYNTHETIC blood sugar and glucose laboratory measurement.",
        "SYNTHETIC knee sprain and joint injury.",
        "SYNTHETIC telescope observes a remote galaxy.",
    ]
    first = real_provider.encode(texts)
    second = real_provider.encode(texts)
    assert first.vectors.shape == (3, 384)
    np.testing.assert_allclose(first.vectors, second.vectors, atol=1e-6, rtol=1e-6)
    np.testing.assert_allclose(np.linalg.norm(first.vectors, axis=1), 1, atol=1e-6)
    query = real_provider.encode(["measurement of blood glucose"])
    assert int(np.argmax(first.vectors @ query.vectors[0])) == 0
    assert real_provider._model.training is False
    report = {
        "dimensions": 384,
        "device": "cpu",
        "cold_load_ms": first.model_load_ms,
        "first_inference_ms": first.inference_ms,
        "repeat_inference_ms": second.inference_ms,
        "query_inference_ms": query.inference_ms,
        "offline_network_guard": "passed",
    }
    (tmp_path / "genuine-inference.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def test_genuine_imported_note_index_reloads_with_semantic_source_links(
    real_provider, tmp_path: Path
) -> None:
    engine, scope = make_engine(tmp_path)
    service = EmbeddingService(engine, real_provider, tmp_path / "indexes")
    first = service.build(scope)
    assert first.manifest.vector_count >= 5 and first.manifest.model.dimensions == 384
    assert service.build(scope).manifest.index_id == first.manifest.index_id
    # A fresh service reads and verifies FAISS plus manifest from disk on every call.
    reloaded = EmbeddingService(engine, real_provider, tmp_path / "indexes")
    result = reloaded.search(
        scope,
        EmbeddingSearchRequest(
            index_id=first.manifest.index_id, query="denial of penicillin allergy", top_k=3
        ),
    )
    assert "penicillin" in result.matches[0].text.lower()
    assert "NEGATION TEST" in result.matches[0].text
    assert result.matches[0].source.source_kind == "clinical_note_chunk"
    assert result.matches[0].source.source_artifact_id is not None
    assert result.matches[0].source.synthetic is True
    report = {
        "index_id": str(first.manifest.index_id),
        "vectors": first.manifest.vector_count,
        "dimensions": 384,
        "inference_ms": first.manifest.inference_ms,
        "query_inference_ms": result.inference_ms,
        "reloaded_semantic_top1_matched_fixture": True,
        "score_kind": result.score_kind,
        "top1_similarity": result.matches[0].score,
    }
    (tmp_path / "genuine-note-index.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    engine.dispose()


def test_real_long_document_and_evidence_embeddings_preserve_separate_corpus(
    real_provider, tmp_path: Path
) -> None:
    long = real_provider.encode(
        ["SYNTHETIC long document. " * 400 + "Final paragraph mentions a telescope."]
    )
    assert long.vectors.shape == (1, 384) and long.window_counts[0] > 1
    engine, _ = make_engine(tmp_path)
    service = EmbeddingService(engine, real_provider, tmp_path / "indexes")
    request = reference_request()
    payload = request.model_dump(mode="json")
    payload["documents"][1]["text"] = "SYNTHETIC document, not a clinical source. " * 200
    request = type(request).model_validate(payload)
    service.import_documents(request)
    scope = EmbeddingScope(
        kind="reference", corpus_id=request.corpus_id, corpus_version=request.corpus_version
    )
    report = service.build(scope)
    assert report.manifest.vector_count == 2
    assert {item.source_kind for item in report.manifest.sources} == {
        "document",
        "evidence_document",
    }
    assert all(item.license == "CC0-1.0" for item in report.manifest.sources)
    whole_position = next(
        index
        for index, source in enumerate(report.manifest.sources)
        if source.source_kind == "document"
    )
    assert report.manifest.sources[whole_position].chunker_version == "whole-document-1.0.0"
    assert report.manifest.window_counts[whole_position] > 1
    result = service.search(
        scope,
        EmbeddingSearchRequest(
            index_id=report.manifest.index_id, query="fictional document", top_k=2
        ),
    )
    assert len(result.matches) == 2
    assert all(item.source.source_artifact_id is None for item in result.matches)
    engine.dispose()
