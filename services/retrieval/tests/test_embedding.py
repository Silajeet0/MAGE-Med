import json
import socket
from pathlib import Path

import pytest
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingScope, EmbeddingSearchRequest
from mage_med_retrieval.embedding import (
    EmbeddingInputError,
    EmbeddingUnavailable,
    SentenceTransformerProvider,
    canonical_json,
    sha256,
)
from pydantic import ValidationError


def test_missing_weights_never_connect_or_create_vectors(tmp_path: Path, monkeypatch) -> None:
    def deny_network(*args, **kwargs):
        raise AssertionError("model inference must never download")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    provider = SentenceTransformerProvider(EmbeddingModelSpec(), tmp_path)
    assert provider.status().status == "unavailable"
    with pytest.raises(EmbeddingUnavailable, match="missing"):
        provider.encode(["SYNTHETIC note; no patient facts are inferred."])
    assert provider.status().status == "unavailable"
    assert not list(tmp_path.rglob("*.faiss"))


def test_corrupt_weights_rejected_before_loading_model(tmp_path: Path) -> None:
    provider = SentenceTransformerProvider(EmbeddingModelSpec(), tmp_path)
    provider.cache_path.mkdir(parents=True)
    (provider.cache_path / "modules.json").write_text("[]", encoding="utf-8")
    # Intentionally corrupt local files, not executable model weights.
    (provider.cache_path / "model.safetensors").write_bytes(b"corrupt fixture")
    (provider.cache_path / "mage-model-manifest.json").write_bytes(
        canonical_json(
            {
                "schema_version": "1.0.0",
                "model": provider.spec.model_dump(mode="json"),
                "files": {"modules.json": sha256(b"[]"), "model.safetensors": "0" * 64},
            }
        )
    )
    with pytest.raises(EmbeddingUnavailable, match="corrupt"):
        provider.encode(["SYNTHETIC corruption test"])
    assert provider.status().status == "unavailable"


@pytest.mark.parametrize("inputs", [[], [""], ["   "], ["bad\x00text"], ["x" * 65537], ["\ud800"]])
def test_invalid_inputs_fail_before_model_load(tmp_path: Path, inputs) -> None:
    with pytest.raises(EmbeddingInputError):
        SentenceTransformerProvider(EmbeddingModelSpec(), tmp_path).encode(inputs)


def test_revision_scope_and_query_contracts_are_strict() -> None:
    with pytest.raises(ValidationError):
        EmbeddingModelSpec(revision="main")
    with pytest.raises(ValidationError):
        EmbeddingScope(kind="reference", patient_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    with pytest.raises(ValidationError):
        EmbeddingSearchRequest(index_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", query="", top_k=100)
    assert json.loads(EmbeddingModelSpec().model_dump_json())["device"] == "cpu"
