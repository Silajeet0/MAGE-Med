"""CPU Sentence Transformers inference from explicitly cached, pinned safe weights."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any, Literal, Protocol

import numpy as np
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingModelStatus
from numpy.typing import NDArray

FloatMatrix = NDArray[np.float32]


class EmbeddingUnavailable(RuntimeError):
    """A local model or adapter is unavailable; no replacement vectors are permitted."""


class EmbeddingInputError(ValueError):
    """Input cannot be represented under the bounded embedding contract."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def runtime_versions() -> dict[str, str]:
    return {
        name: version(name)
        for name in (
            "sentence-transformers",
            "transformers",
            "torch",
            "numpy",
            "faiss-cpu",
            "huggingface-hub",
        )
    }


@dataclass(frozen=True)
class EmbeddingBatch:
    vectors: FloatMatrix
    inference_ms: float
    model_load_ms: float
    window_counts: list[int]


class EmbeddingProvider(Protocol):
    """Replaceable model boundary: configuration, availability and bounded batch inference."""

    spec: EmbeddingModelSpec
    batch_size: int
    cpu_threads: int

    def status(self) -> EmbeddingModelStatus: ...

    def encode(self, texts: list[str]) -> EmbeddingBatch: ...


class SentenceTransformerProvider:
    def __init__(
        self,
        spec: EmbeddingModelSpec,
        cache_root: Path,
        *,
        batch_size: int = 16,
        cpu_threads: int = 2,
    ) -> None:
        if not 1 <= batch_size <= 128 or not 1 <= cpu_threads <= 32:
            raise EmbeddingInputError("invalid batch size or CPU thread limit")
        self.spec = spec
        self.batch_size = batch_size
        self.cpu_threads = cpu_threads
        self.cache_path = cache_root.resolve() / spec.model_id.replace("/", "--") / spec.revision
        self._model: Any = None
        self._failed = False
        self._lock = threading.RLock()

    def status(self) -> EmbeddingModelStatus:
        cached = (self.cache_path / "mage-model-manifest.json").is_file()
        state: Literal["unavailable", "cached_not_loaded", "loaded"] = (
            "loaded"
            if self._model is not None
            else "cached_not_loaded"
            if cached and not self._failed
            else "unavailable"
        )
        return EmbeddingModelStatus(model=self.spec, status=state)

    def cache_weights(self) -> Path:
        """Explicit setup only. The API and tests never call the network download path."""

        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        from huggingface_hub import snapshot_download

        try:
            snapshot_download(
                repo_id=self.spec.model_id,
                revision=self.spec.revision,
                local_dir=self.cache_path,
                token=False,
                max_workers=2,
                allow_patterns=["*.json", "*.txt", "*.safetensors", "README.md", "LICENSE*"],
                ignore_patterns=["onnx/*", "openvino/*"],
            )
            files = {
                path.relative_to(self.cache_path).as_posix(): sha256(path.read_bytes())
                for path in sorted(self.cache_path.rglob("*"))
                if path.is_file()
                and ".cache" not in path.relative_to(self.cache_path).parts
                and path.name != "mage-model-manifest.json"
            }
            if "modules.json" not in files or not any(
                name.endswith(".safetensors") for name in files
            ):
                raise EmbeddingUnavailable("model cache lacks Sentence Transformers safe weights")
            (self.cache_path / "mage-model-manifest.json").write_bytes(
                canonical_json(
                    {
                        "schema_version": "1.0.0",
                        "model": self.spec.model_dump(mode="json"),
                        "files": files,
                    }
                )
            )
            self._verify_cache()
            return self.cache_path
        except EmbeddingUnavailable:
            raise
        except Exception as exc:
            raise EmbeddingUnavailable(
                "pinned model download failed; inference remains unavailable"
            ) from exc

    def _verify_cache(self) -> None:
        try:
            manifest_path = self.cache_path / "mage-model-manifest.json"
            if not manifest_path.is_file() or manifest_path.stat().st_size > 1_000_000:
                raise ValueError("model manifest absent or oversized")
            manifest = json.loads(manifest_path.read_bytes())
            if manifest["schema_version"] != "1.0.0" or manifest["model"] != self.spec.model_dump(
                mode="json"
            ):
                raise ValueError("model cache specification mismatch")
            files = manifest["files"]
            if "modules.json" not in files or not any(
                name.endswith(".safetensors") for name in files
            ):
                raise ValueError("safe model files missing")
            for relative, expected in files.items():
                path = (self.cache_path / relative).resolve()
                if (
                    not path.is_relative_to(self.cache_path)
                    or sha256(path.read_bytes()) != expected
                ):
                    raise ValueError("model file checksum mismatch")
        except Exception as exc:
            raise EmbeddingUnavailable(
                "pinned local model weights are missing, corrupt or incompatible"
            ) from exc

    def _load(self) -> float:
        if self._model is not None:
            return 0.0  # Actual cache hit: no loading occurred in this call.
        try:
            self._verify_cache()
        except EmbeddingUnavailable:
            self._failed = True
            raise
        started = perf_counter()
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        try:
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(self.cpu_threads)
            torch.use_deterministic_algorithms(True)
            model = SentenceTransformer(
                str(self.cache_path),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                token=False,
                model_kwargs={"use_safetensors": True},
            )
            if model.get_embedding_dimension() != self.spec.dimensions:
                raise ValueError("model dimension mismatch")
            if model.max_seq_length < self.spec.max_sequence_tokens:
                raise ValueError("configured token window exceeds model capability")
            model.max_seq_length = self.spec.max_sequence_tokens
            model.eval()
            self._model = model
            self._failed = False
        except Exception as exc:
            self._failed = True
            raise EmbeddingUnavailable(
                "local Sentence Transformers model could not be loaded"
            ) from exc
        return (perf_counter() - started) * 1000

    def encode(self, texts: list[str]) -> EmbeddingBatch:
        if (
            not texts
            or len(texts) > 128
            or any(
                not isinstance(text, str) or not text.strip() or "\x00" in text or len(text) > 65536
                for text in texts
            )
        ):
            raise EmbeddingInputError(
                "expected 1-128 nonempty UTF-8 text inputs of at most 65536 characters"
            )
        try:
            for text in texts:
                text.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise EmbeddingInputError("embedding input is not valid UTF-8 text") from exc
        with self._lock:
            load_ms = self._load()
            started = perf_counter()
            try:
                tokenizer = self._model.tokenizer
                # The tokenizer's overflow mapping retains every token without decoding
                # WordPiece fragments back to text or silently discarding a long tail.
                tokenized = tokenizer(
                    texts,
                    max_length=self.spec.max_sequence_tokens,
                    truncation=True,
                    stride=0,
                    return_overflowing_tokens=True,
                    padding=False,
                    return_attention_mask=True,
                    verbose=False,
                )
                mapping = tokenized.pop("overflow_to_sample_mapping")
                order = sorted(range(len(mapping)), key=lambda index: (mapping[index], index))
                windows: list[Any] = []
                weights: list[int] = []
                counts = [0] * len(texts)
                special_tokens = tokenizer.num_special_tokens_to_add(pair=False)
                for index in order:
                    window = {
                        key: values[index]
                        for key, values in tokenized.items()
                        if key in tokenizer.model_input_names
                    }
                    token_count = sum(window["attention_mask"]) - special_tokens
                    if token_count <= 0 or len(window["input_ids"]) > self.spec.max_sequence_tokens:
                        raise EmbeddingInputError(
                            "text has no representable tokens or an invalid window"
                        )
                    windows.append(window)
                    weights.append(token_count)
                    counts[mapping[index]] += 1
                if any(count == 0 for count in counts):
                    raise EmbeddingInputError("text has no representable tokens")
                import torch

                window_vectors: list[FloatMatrix] = []
                with torch.inference_mode():
                    for offset in range(0, len(windows), self.batch_size):
                        features = tokenizer.pad(
                            windows[offset : offset + self.batch_size],
                            padding=True,
                            return_tensors="pt",
                        )
                        output = self._model(dict(features))["sentence_embedding"]
                        values = output.detach().cpu().numpy().astype(np.float32)
                        norms = np.linalg.norm(values, axis=1, keepdims=True)
                        if not np.isfinite(values).all() or np.any(norms <= 0):
                            raise ValueError("invalid window embedding produced")
                        window_vectors.append(values / norms)
                encoded = np.concatenate(window_vectors)
                vectors: list[FloatMatrix] = []
                cursor = 0
                for count in counts:
                    # Long sources retain every token via weighted window aggregation.
                    vector = np.average(
                        encoded[cursor : cursor + count],
                        axis=0,
                        weights=weights[cursor : cursor + count],
                    ).astype(np.float32)
                    norm = float(np.linalg.norm(vector))
                    if not np.isfinite(vector).all() or not np.isfinite(norm) or norm <= 0:
                        raise ValueError("invalid embedding produced")
                    vectors.append(vector / norm)
                    cursor += count
                matrix = np.ascontiguousarray(np.stack(vectors), dtype=np.float32)
                if matrix.shape != (len(texts), self.spec.dimensions):
                    raise ValueError("embedding shape mismatch")
            except EmbeddingInputError:
                raise
            except Exception as exc:
                raise EmbeddingUnavailable(
                    "local embedding inference failed; no vectors were published"
                ) from exc
            return EmbeddingBatch(matrix, (perf_counter() - started) * 1000, load_ms, counts)
