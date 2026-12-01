"""Versioned deterministic retrieval contracts; no answer generation."""

from datetime import UTC, date, datetime, time
from typing import Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from mage_med_contracts.clinical import AssertionType, DataModality, VerificationStatus

RetrievalMethod = Literal["structured", "keyword", "vector", "graph"]
RetrievalMode = Literal["vector_only", "graph_only", "hybrid"]
ClinicalTimestamp = AwareDatetime | date


class RetrievalContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def boundary(value: datetime | date, *, end: bool = False) -> datetime:
    if isinstance(value, datetime):
        return value.astimezone(UTC)
    return datetime.combine(value, time.max if end else time.min, UTC)


class RetrievalLimits(RetrievalContract):
    top_k: int = Field(default=20, ge=1, le=100)
    structured: int = Field(default=30, ge=1, le=100)
    keyword: int = Field(default=30, ge=1, le=100)
    vector: int = Field(default=30, ge=1, le=100)
    graph: int = Field(default=100, ge=1, le=500)
    graph_seeds: int = Field(default=16, ge=1, le=64)
    graph_hops: Literal[1, 2] = 2


class RetrievalWeights(RetrievalContract):
    structured: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    keyword: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    vector: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)
    graph: float = Field(default=1, gt=0, le=10, allow_inf_nan=False)


class RetrievalRequest(RetrievalContract):
    query: str = Field(min_length=1, max_length=8192)
    mode: RetrievalMode = "hybrid"
    index_id: UUID | None = None
    encounter_id: UUID | None = None
    date_from: ClinicalTimestamp | None = None
    date_to: ClinicalTimestamp | None = None
    include_unknown_time: bool = False
    limits: RetrievalLimits = Field(default_factory=RetrievalLimits)
    weights: RetrievalWeights = Field(default_factory=RetrievalWeights)
    rrf_k: int = Field(default=60, ge=1, le=1000)

    @field_validator("query")
    @classmethod
    def valid_query(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("query requires nonempty UTF-8 text")
        value.encode("utf-8")
        return value

    @model_validator(mode="after")
    def ordered_times(self) -> "RetrievalRequest":
        if self.date_from and self.date_to:
            if boundary(self.date_from) > boundary(self.date_to, end=True):
                raise ValueError("date_from must not exceed date_to")
        if self.mode == "graph_only" and self.index_id is not None:
            raise ValueError("graph-only retrieval does not use an embedding index")
        return self


class RetrievalSource(RetrievalContract):
    record_id: UUID
    record_type: str
    document_id: UUID | None = None
    chunk_id: UUID | None = None
    source_artifact_id: UUID
    source_locator: str
    artifact_sha256: str
    content_sha256: str
    resource_type: str | None = None
    resource_id: str | None = None
    import_manifest_id: UUID
    dataset_id: str
    dataset_version: str
    provenance_href: str
    content_href: str
    start_offset: int | None = None
    end_offset: int | None = None
    original_start_offset: int | None = None
    original_end_offset: int | None = None
    chunker_version: str | None = None
    section: str | None = None
    source_verified: Literal[True] = True


class RetrievedRelationship(RetrievalContract):
    relationship_id: UUID
    relationship_type: str
    source_id: UUID
    target_id: UUID
    patient_id: UUID
    source_artifact_id: UUID
    provenance_id: UUID
    assertion_type: AssertionType
    verification_status: VerificationStatus
    causal: Literal[False] = False


class RetrievalContribution(RetrievalContract):
    method: RetrievalMethod
    rank: int = Field(ge=1)
    raw_score: float = Field(allow_inf_nan=False)
    normalized_score: float = Field(ge=0, le=1, allow_inf_nan=False)
    fusion_contribution: float = Field(ge=0, allow_inf_nan=False)


class RetrievedEvidence(RetrievalContract):
    evidence_id: UUID
    patient_id: UUID
    encounter_id: UUID | None = None
    content: str | None = None
    structured_fact: dict[str, Any] | None = None
    source: RetrievalSource
    modality: DataModality
    timestamp: ClinicalTimestamp | None = None
    timestamp_basis: Literal["clinical_event_time", "unknown"]
    recorded_time: AwareDatetime | None = None
    imported_at: AwareDatetime
    assertion_type: AssertionType
    synthetic: bool
    retrieval_methods: list[RetrievalMethod] = Field(default_factory=list)
    retrieval_score: float = Field(default=0, ge=0, le=1, allow_inf_nan=False)
    contributions: list[RetrievalContribution] = Field(default_factory=list)
    graph_relationships: list[RetrievedRelationship] = Field(default_factory=list)
    stance: Literal["unassessed"] = "unassessed"


class RetrievalMethodStatus(RetrievalContract):
    method: RetrievalMethod
    status: Literal["available", "degraded", "unavailable", "not_run"]
    candidate_count: int = Field(default=0, ge=0)
    latency_ms: float = Field(default=0, ge=0, allow_inf_nan=False)
    reason: str | None = None


class RetrievalResponse(RetrievalContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    pipeline_version: Literal["patient-graphrag-1.0.0"] = "patient-graphrag-1.0.0"
    patient_id: UUID
    mode: RetrievalMode
    status: Literal["available", "degraded", "unavailable"]
    normalized_query: str
    query_terms: list[str]
    query_processing_version: Literal["unicode-lexical-1.0.0"] = "unicode-lexical-1.0.0"
    filters: dict[str, Any]
    limits: RetrievalLimits
    weights: RetrievalWeights
    rrf_k: int
    index_id: UUID | None = None
    source_fingerprint: str
    score_kind: Literal["weighted_rrf_normalized_not_clinical_probability"] = (
        "weighted_rrf_normalized_not_clinical_probability"
    )
    results: list[RetrievedEvidence]
    methods: list[RetrievalMethodStatus]
    supporting: list[UUID] = Field(default_factory=list)
    contradicting: list[UUID] = Field(default_factory=list)
    stance_assessment: Literal["not_performed"] = "not_performed"
    stale: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    rejected_graph_paths: int = 0
    elapsed_ms: float = Field(ge=0, allow_inf_nan=False)
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"
