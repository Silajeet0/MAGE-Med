"""Immutable local FAISS projections verified against trusted SQLite metadata before loading."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import UUID

import numpy as np
from mage_med_contracts.embeddings import EmbeddingIndexManifest, EmbeddingModelSpec, EmbeddingScope

from mage_med_retrieval.embedding import FloatMatrix, canonical_json, runtime_versions, sha256


class IndexUnavailable(RuntimeError):
    """An index is missing or corrupt; never return made-up retrieval results."""


class IndexIncompatible(IndexUnavailable):
    """The source snapshot, model, or runtime no longer matches an index."""


class FaissArtifacts:
    def __init__(self, root: Path, *, cpu_threads: int = 2) -> None:
        self.root = root.resolve()
        self.cpu_threads = cpu_threads

    def _directory(self, scope: EmbeddingScope, index_id: UUID) -> Path:
        scope_id = (
            str(scope.patient_id)
            if scope.kind == "patient"
            else sha256(canonical_json(scope.model_dump(mode="json")))
        )
        path = (self.root / scope.kind / scope_id / str(index_id)).resolve()
        if not path.is_relative_to(self.root):
            raise IndexUnavailable("index path is outside the configured root")
        return path

    def serialize(self, vectors: FloatMatrix) -> bytes:
        if vectors.ndim != 2 or not vectors.shape[0] or not np.isfinite(vectors).all():
            raise IndexUnavailable("invalid embedding matrix")
        if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5):
            raise IndexUnavailable("embedding vectors must be L2-normalized")
        try:
            import faiss

            faiss.omp_set_num_threads(self.cpu_threads)
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(np.ascontiguousarray(vectors, dtype=np.float32))
            return bytes(faiss.serialize_index(index))
        except Exception as exc:
            raise IndexUnavailable("FAISS CPU index creation failed") from exc

    def publish(self, manifest: EmbeddingIndexManifest, data: bytes) -> str:
        destination = self._directory(manifest.scope, manifest.index_id)
        if sha256(data) != manifest.faiss_sha256:
            raise IndexUnavailable("index data does not match its manifest")
        manifest_bytes = canonical_json(manifest.model_dump(mode="json"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        # The checked temporary directory is owned by this operation. No existing index is removed.
        with TemporaryDirectory(prefix=".building-", dir=destination.parent) as temporary:
            staging = Path(temporary).resolve()
            if not staging.is_relative_to(self.root) or not destination.is_relative_to(self.root):
                raise IndexUnavailable("index publication path is outside the configured root")
            (staging / "index.faiss").write_bytes(data)
            (staging / "manifest.json").write_bytes(manifest_bytes)
            os.replace(staging, destination)
        return sha256(manifest_bytes)

    def load(
        self,
        scope: EmbeddingScope,
        index_id: UUID,
        *,
        manifest_sha256: str,
        model: EmbeddingModelSpec,
        source_fingerprint: str,
    ) -> tuple[EmbeddingIndexManifest, Any]:
        directory = self._directory(scope, index_id)
        try:
            manifest_path = directory / "manifest.json"
            if (
                not manifest_path.resolve().is_relative_to(directory)
                or manifest_path.stat().st_size > 8 * 1024 * 1024
            ):
                raise ValueError("manifest exceeds the limit")
            manifest_bytes = manifest_path.read_bytes()
            if sha256(manifest_bytes) != manifest_sha256:
                raise ValueError("manifest checksum mismatch")
            manifest = EmbeddingIndexManifest.model_validate_json(manifest_bytes)
            if manifest.index_id != index_id or manifest.scope != scope:
                raise ValueError("index scope/identity mismatch")
            if manifest.model != model or manifest.library_versions != runtime_versions():
                raise IndexIncompatible(
                    "index model or runtime is incompatible; rebuild explicitly"
                )
            if manifest.source_fingerprint != source_fingerprint:
                raise IndexIncompatible("index sources are stale; rebuild explicitly")
            path = directory / "index.faiss"
            maximum = manifest.vector_count * manifest.model.dimensions * 4 + 4096
            if not path.resolve().is_relative_to(directory) or path.stat().st_size > maximum:
                raise ValueError("index file escapes its root or exceeds the limit")
            data = path.read_bytes()
            if sha256(data) != manifest.faiss_sha256:
                raise ValueError("FAISS checksum mismatch")
            # Only our checksummed files enter FAISS; arbitrary index files are unsafe.
            import faiss

            faiss.omp_set_num_threads(self.cpu_threads)
            index = faiss.deserialize_index(np.frombuffer(data, dtype=np.uint8).copy())
            if (
                not isinstance(index, faiss.IndexFlatIP)
                or index.d != model.dimensions
                or index.ntotal != manifest.vector_count
            ):
                raise ValueError("FAISS shape/type is inconsistent with metadata")
            return manifest, index
        except IndexIncompatible:
            raise
        except Exception as exc:
            raise IndexUnavailable(
                "persisted embedding index is missing, corrupt or inconsistent"
            ) from exc

    @staticmethod
    def search(
        index: Any, query: FloatMatrix, sources: list[Any], limit: int
    ) -> list[tuple[int, float]]:
        if (
            query.shape != (1, index.d)
            or not np.isfinite(query).all()
            or not np.allclose(np.linalg.norm(query, axis=1), 1.0, atol=1e-5)
        ):
            raise IndexUnavailable("query embedding is inconsistent with the index")
        try:
            scores, positions = index.search(query, index.ntotal)
        except Exception as exc:
            raise IndexUnavailable("FAISS search failed") from exc
        ranked = [
            (int(position), float(score))
            for position, score in zip(positions[0], scores[0], strict=True)
        ]
        if any(position < 0 or not np.isfinite(score) for position, score in ranked):
            raise IndexUnavailable("FAISS returned invalid results")
        ranked.sort(key=lambda item: (-item[1], str(sources[item[0]].source_id)))
        return ranked[:limit]
