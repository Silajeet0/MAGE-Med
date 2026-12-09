"""Versioned local embedding/index contracts; similarity is not clinical confidence."""

from datetime import date
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from mage_med_contracts.clinical import AwareDateTime


class EmbeddingContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


ReferenceLicense = Literal[
    "CC0-1.0",
    "CC-BY-4.0",
    "CC-BY-SA-4.0",
    "Apache-2.0",
    "MIT",
    "LicenseRef-NLM-Public-Domain",
    "LicenseRef-NLM-Health-Topics",
    "LicenseRef-NLM-MeSH",
]


def validate_reference_permission(license: str, locator: str) -> None:
    """Keep NLM source permissions distinct; none license linked vendor content."""
    url = urlsplit(locator)
    if license.startswith("LicenseRef-NLM-"):
        import re

        common = url.scheme == "https" and not url.query and not url.fragment
        common = common and not url.username and not url.password and url.port in {None, 443}
        allowed = False
        if license == "LicenseRef-NLM-Public-Domain":
            allowed = url.hostname == "medlineplus.gov" and url.path.startswith("/lab-tests/")
        elif license == "LicenseRef-NLM-Health-Topics":
            allowed = url.hostname == "medlineplus.gov" and bool(
                re.fullmatch(r"/[a-z0-9-]+\.html", url.path)
            )
        elif license == "LicenseRef-NLM-MeSH":
            allowed = url.hostname == "id.nlm.nih.gov" and bool(
                re.fullmatch(r"/mesh/D[0-9]+", url.path)
            )
        if not common or not allowed or ".." in url.path.split("/"):
            raise ValueError("NLM permission does not cover this source")


class EmbeddingModelSpec(EmbeddingContract):
    model_id: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2", pattern=r"^[\w.-]+/[\w.-]+$"
    )
    revision: str = Field(
        default="1110a243fdf4706b3f48f1d95db1a4f5529b4d41", pattern=r"^[0-9a-f]{40}$"
    )
    license: str = Field(default="Apache-2.0", min_length=1, max_length=128)
    dimensions: int = Field(default=384, ge=1, le=4096)
    max_sequence_tokens: int = Field(default=256, ge=8, le=8192)
    device: Literal["cpu"] = "cpu"
    normalization: Literal["l2"] = "l2"
    preprocessing: Literal["token-window-weighted-mean-l2-v1"] = "token-window-weighted-mean-l2-v1"
    task: Literal["semantic_similarity"] = "semantic_similarity"


class EmbeddingScope(EmbeddingContract):
    kind: Literal["patient", "reference"]
    patient_id: UUID | None = None
    corpus_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    corpus_version: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def validate_scope(self) -> "EmbeddingScope":
        if self.kind == "patient":
            if (
                self.patient_id is None
                or self.corpus_id is not None
                or self.corpus_version is not None
            ):
                raise ValueError("patient index requires only patient scope")
        elif self.patient_id is not None or not self.corpus_id or not self.corpus_version:
            raise ValueError("reference index requires only corpus ID/version")
        return self


class EmbeddingSource(EmbeddingContract):
    source_id: UUID
    document_id: UUID
    source_kind: Literal["clinical_note_chunk", "document", "evidence_document"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_artifact_id: UUID | None = None
    document_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_locator: str = Field(min_length=1, max_length=2048)
    chunker_version: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    original_start_offset: int | None = None
    original_end_offset: int | None = None
    synthetic: bool
    section: str | None = None
    title: str | None = None
    publisher: str | None = None
    document_version: str | None = None
    publication_date: date | None = None
    license: str | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "EmbeddingSource":
        if self.end_offset <= self.start_offset:
            raise ValueError("source offsets must be ordered")
        if (self.original_start_offset is None) != (self.original_end_offset is None):
            raise ValueError("original offsets must be supplied together")
        if self.original_start_offset is not None and self.original_end_offset is not None:
            if not 0 <= self.original_start_offset < self.original_end_offset:
                raise ValueError("original offsets must be ordered")
        if self.source_kind == "clinical_note_chunk" and self.source_artifact_id is None:
            raise ValueError("clinical embeddings require their immutable source artifact")
        if self.source_kind != "clinical_note_chunk" and not all(
            (self.license, self.publisher, self.document_version, self.title)
        ):
            raise ValueError("reference embeddings require licensed document provenance")
        return self


class EmbeddingIndexManifest(EmbeddingContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    index_id: UUID
    scope: EmbeddingScope
    model: EmbeddingModelSpec
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: AwareDateTime
    index_type: Literal["IndexFlatIP"] = "IndexFlatIP"
    score_kind: Literal["cosine_similarity_not_clinical_probability"] = (
        "cosine_similarity_not_clinical_probability"
    )
    faiss_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    vector_count: int = Field(ge=1, le=4096)
    sources: list[EmbeddingSource] = Field(min_length=1, max_length=4096)
    window_counts: list[int] = Field(min_length=1, max_length=4096)
    library_versions: dict[str, str]
    batch_size: int = Field(ge=1, le=128)
    cpu_threads: int = Field(ge=1, le=32)
    inference_ms: float = Field(ge=0, allow_inf_nan=False)
    model_load_ms: float = Field(ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_rows(self) -> "EmbeddingIndexManifest":
        if len(self.sources) != self.vector_count or len(self.window_counts) != self.vector_count:
            raise ValueError("manifest rows must match vector count")
        if len({source.source_id for source in self.sources}) != self.vector_count:
            raise ValueError("manifest source IDs must be unique")
        if any(count < 1 for count in self.window_counts):
            raise ValueError("every vector must derive from at least one inference window")
        if any(
            (source.source_kind == "clinical_note_chunk") != (self.scope.kind == "patient")
            for source in self.sources
        ):
            raise ValueError("patient and reference source kinds cannot mix")
        return self


class EmbeddingIndexReport(EmbeddingContract):
    manifest: EmbeddingIndexManifest
    reused: bool = False


class EmbeddingSearchRequest(EmbeddingContract):
    index_id: UUID
    query: str = Field(min_length=1, max_length=8192)
    top_k: int = Field(default=5, ge=1, le=50)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("query must contain nonempty plain text")
        value.encode("utf-8")
        return value


class EmbeddingMatch(EmbeddingContract):
    rank: int = Field(ge=1)
    score: float = Field(allow_inf_nan=False)
    source: EmbeddingSource
    text: str


class EmbeddingSearchResponse(EmbeddingContract):
    index_id: UUID
    model: EmbeddingModelSpec
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"
    score_kind: Literal["cosine_similarity_not_clinical_probability"] = (
        "cosine_similarity_not_clinical_probability"
    )
    inference_ms: float = Field(ge=0, allow_inf_nan=False)
    matches: list[EmbeddingMatch]


class ReferenceDocumentInput(EmbeddingContract):
    source_id: str = Field(min_length=1, max_length=128)
    kind: Literal["document", "evidence_document"] = "evidence_document"
    embedding_granularity: Literal["document", "chunks"] = "chunks"
    title: str = Field(min_length=1, max_length=512)
    publisher: str = Field(min_length=1, max_length=256)
    source_locator: str = Field(min_length=1, max_length=2048)
    version: str = Field(min_length=1, max_length=128)
    publication_date: date | None = None
    license: ReferenceLicense
    text: str = Field(min_length=1, max_length=65536)
    synthetic: bool = True

    @model_validator(mode="after")
    def validate_permission_scope(self) -> "ReferenceDocumentInput":
        validate_reference_permission(self.license, self.source_locator)
        return self

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("reference document requires nonempty plain text")
        value.encode("utf-8")
        return value


class ReferenceDocumentsRequest(EmbeddingContract):
    corpus_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    corpus_version: str = Field(min_length=1, max_length=128)
    documents: list[ReferenceDocumentInput] = Field(min_length=1, max_length=20)


class ReferenceDocumentsResponse(EmbeddingContract):
    corpus_id: str
    corpus_version: str
    document_ids: list[UUID]
    chunk_count: int
    reused: bool


class EmbeddingModelStatus(EmbeddingContract):
    model: EmbeddingModelSpec
    status: Literal["unavailable", "cached_not_loaded", "loaded"]
    offline_inference: Literal[True] = True
    training_enabled: Literal[False] = False
