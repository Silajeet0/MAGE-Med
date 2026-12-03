"""Reference evidence is external knowledge, never a patient modality or finding."""

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from mage_med_contracts.embeddings import ReferenceLicense
from mage_med_contracts.reference import Checksum, Identifier, ReferenceContract
from mage_med_contracts.retrieval import RetrievalMode

ReferenceMethod = Literal["vector", "keyword", "concept", "graph"]


class CorpusScope(ReferenceContract):
    corpus_id: Identifier
    corpus_version: str = Field(min_length=1, max_length=128)

    @property
    def authorization_key(self) -> str:
        return self.corpus_id + "@" + self.corpus_version


class ReferenceRetrievalRequest(CorpusScope):
    schema_version: Literal["1.0.0"] = "1.0.0"
    query: str = Field(min_length=1, max_length=512)
    mode: RetrievalMode = "hybrid"
    concept_ids: list[UUID] = Field(default_factory=list, max_length=16)
    top_k: int = Field(default=4, ge=1, le=12, strict=True)
    channel_limit: int = Field(default=30, ge=1, le=100, strict=True)
    graph_limit: int = Field(default=100, ge=1, le=500, strict=True)
    index_id: UUID | None = None
    rrf_k: int = Field(default=60, ge=1, le=1000, strict=True)
    # Fixed public-channel names prevent arbitrary query/tool configuration.
    vector_weight: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    keyword_weight: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    concept_weight: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    graph_weight: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)

    @model_validator(mode="after")
    def valid_query(self) -> "ReferenceRetrievalRequest":
        if not self.query.strip() or "\x00" in self.query:
            raise ValueError("reference query requires nonempty text")
        self.query.encode("utf-8")
        if self.mode == "graph_only" and self.index_id is not None:
            raise ValueError("graph-only reference search does not use an index")
        if len(set(self.concept_ids)) != len(self.concept_ids):
            raise ValueError("duplicate reference concepts")
        return self


class ReferenceContribution(ReferenceContract):
    method: ReferenceMethod
    rank: int = Field(ge=1)
    raw_score: float = Field(allow_inf_nan=False)
    normalized_score: float = Field(ge=0, le=1, allow_inf_nan=False)
    fusion_contribution: float = Field(gt=0, allow_inf_nan=False)


class ReferenceGraphEdge(ReferenceContract):
    relationship_id: UUID
    source_id: UUID
    target_id: UUID
    relationship_type: Literal["MAPS_TO", "MENTIONS_CONCEPT", "ASSOCIATED_WITH", "DERIVED_FROM"]
    provenance: dict[str, Any]
    clinical_verification: Literal["UNVERIFIED"] = "UNVERIFIED"
    causal: Literal[False] = False


class ReferenceGraphPath(ReferenceContract):
    node_ids: list[UUID] = Field(min_length=4, max_length=6)
    node_kinds: list[str] = Field(min_length=4, max_length=6)
    edges: list[ReferenceGraphEdge] = Field(min_length=3, max_length=4)
    scope: Literal["public_reference_only"] = "public_reference_only"


class ReferenceEvidence(CorpusScope):
    schema_version: Literal["1.0.0"] = "1.0.0"
    evidence_type: Literal["external_reference"] = "external_reference"
    evidence_id: str = Field(pattern=r"^ref:[0-9a-f-]{36}$")
    document_id: UUID
    document_version: str
    chunk_id: UUID
    source_artifact_id: UUID
    title: str
    source_organization: str
    source_url: str
    license: ReferenceLicense
    publication_date: date | None
    source_updated_date: date | None
    excerpt: str = Field(min_length=1, max_length=10000)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    original_start_offset: int = Field(ge=0)
    original_end_offset: int = Field(gt=0)
    section: str | None
    source_content_sha256: Checksum
    chunk_sha256: Checksum
    corpus_fingerprint: Checksum
    imported_at: AwareDatetime
    retrieved_at: AwareDatetime
    concept_ids: list[UUID] = Field(default_factory=list, max_length=100)
    graph_paths: list[ReferenceGraphPath] = Field(default_factory=list, max_length=500)
    contributions: list[ReferenceContribution] = Field(default_factory=list, max_length=4)
    ranking_score: float = Field(default=0, ge=0, le=1, allow_inf_nan=False)
    score_semantics: Literal["weighted_rrf_normalized_not_clinical_probability"] = (
        "weighted_rrf_normalized_not_clinical_probability"
    )
    provenance: dict[str, Any]
    applicability_limitations: list[str] = Field(min_length=1, max_length=40)
    support_status: Literal["source_span_verified_clinical_meaning_unverified"] = (
        "source_span_verified_clinical_meaning_unverified"
    )
    review_required: Literal[True] = True

    @model_validator(mode="after")
    def span_identity(self) -> "ReferenceEvidence":
        if self.evidence_id != f"ref:{self.chunk_id}":
            raise ValueError("reference citation must identify its chunk")
        if (
            self.end_offset <= self.start_offset
            or self.original_end_offset <= self.original_start_offset
        ):
            raise ValueError("reference source offsets must be ordered")
        return self


class ReferenceChannelStatus(ReferenceContract):
    method: ReferenceMethod
    status: Literal["available", "unavailable", "not_run"]
    candidate_count: int = Field(default=0, ge=0)
    reason: str | None = None


class ReferenceRetrievalResponse(CorpusScope):
    schema_version: Literal["1.0.0"] = "1.0.0"
    pipeline_version: Literal["reference-graphrag-1.0.0"] = "reference-graphrag-1.0.0"
    request: ReferenceRetrievalRequest
    status: Literal["available", "degraded", "unavailable"]
    normalized_query: str
    matched_concept_ids: list[UUID]
    source_fingerprint: Checksum | None
    index_id: UUID | None = None
    results: list[ReferenceEvidence] = Field(max_length=12)
    channels: list[ReferenceChannelStatus]
    missing: list[str]
    limitations: list[str]
    retrieved_at: AwareDatetime
    elapsed_ms: float = Field(ge=0, allow_inf_nan=False)
    review_required: Literal[True] = True
