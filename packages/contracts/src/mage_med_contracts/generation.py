"""Source-grounded synthesis and local generation runtime contracts."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from mage_med_contracts.reference_workflow import ReferenceAnalysis, UnifiedEvidencePackage
from mage_med_contracts.retrieval import ClinicalTimestamp, RetrievalRequest, RetrievedEvidence
from mage_med_contracts.verification import VerificationReport


class GenerationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GroundedFinding(GenerationContract):
    evidence_id: UUID
    quote: str = Field(min_length=1, max_length=4096)


class CandidateExplanation(GenerationContract):
    candidate: GroundedFinding
    basis: list[GroundedFinding] = Field(min_length=1, max_length=4)
    status: Literal["unverified_hypothesis"]
    is_diagnosis: Literal[False]


class PotentialConflict(GenerationContract):
    first: GroundedFinding
    second: GroundedFinding
    status: Literal["potential_conflict_requires_review"]


class ClinicalSynthesisDraft(GenerationContract):
    patient_summary: list[GroundedFinding] = Field(min_length=1, max_length=4)
    relevant_observations: list[GroundedFinding] = Field(min_length=1, max_length=8)
    candidate_explanations: list[CandidateExplanation] = Field(max_length=4)
    contradictory_evidence: list[PotentialConflict] = Field(max_length=4)
    missing_information: list[str] = Field(max_length=12)
    uncertainty: list[
        Literal[
            "source_content_unverified",
            "limited_retrieval_context",
            "potential_conflicts_unverified",
            "clinical_review_required",
        ]
    ] = Field(min_length=1, max_length=4)
    review_required: Literal[True]
    review_status: Literal["pending_clinician_review"]


class ClinicalSynthesis(ClinicalSynthesisDraft):
    supporting_evidence_ids: list[UUID] = Field(min_length=1, max_length=12)


class SynthesisRequest(GenerationContract):
    retrieval: RetrievalRequest


class SynthesisSelection(GenerationContract):
    """Actual authorized inputs; this is not a fabricated retrieval response."""

    question: str = Field(min_length=1, max_length=8192)
    evidence: list[RetrievedEvidence] = Field(min_length=1, max_length=128)
    source_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    as_of: AwareDatetime
    status: Literal["available", "degraded"]
    context_origin: Literal["server_retrieval", "authorized_workflow_artifacts"]
    missing: list[str] = Field(default_factory=list)
    stale: list[str] = Field(default_factory=list)
    window_start: ClinicalTimestamp | None = None
    window_end: ClinicalTimestamp | None = None
    encounter_id: UUID | None = None


class LLMModelInfo(GenerationContract):
    provider: str
    endpoint: str
    model: str
    digest: str
    runtime_version: str
    family: str
    parameter_size: str
    quantization: str
    context_length: int = Field(gt=0)
    license: str
    license_sha256: str


class LLMAvailability(GenerationContract):
    status: Literal["available", "unavailable"]
    configured_model: str
    provider: str
    model_info: LLMModelInfo | None = None
    error_code: str | None = None


class GenerationMetrics(GenerationContract):
    attempts: int = Field(ge=1)
    elapsed_ms: float = Field(ge=0, allow_inf_nan=False)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    provider_total_duration_ns: int | None = Field(default=None, ge=0)
    provider_load_duration_ns: int | None = Field(default=None, ge=0)


class SynthesisResponse(GenerationContract):
    reference_context_evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    reference_analysis: ReferenceAnalysis | None = None
    evidence_package: UnifiedEvidencePackage | None = None
    schema_version: Literal["1.0.0"] = "1.0.0"
    run_id: UUID
    patient_id: UUID
    generated_at: AwareDatetime
    synthetic: bool
    synthesis: ClinicalSynthesis
    model_info: LLMModelInfo
    parameters: dict[str, int | float]
    prompt_version: str
    prompt_sha256: str
    output_schema_version: Literal["1.0.0"] = "1.0.0"
    output_schema_sha256: str
    context_sha256: str
    context_bytes: int
    context_evidence_ids: list[UUID]
    omitted_evidence_count: int
    retrieval_status: Literal["available", "degraded"]
    retrieval_source_fingerprint: str
    evidence: list[RetrievedEvidence]
    metrics: GenerationMetrics
    verification_report: VerificationReport | None = None
    grounding_policy: Literal["exact-source-excerpts-1.0.0"] = "exact-source-excerpts-1.0.0"
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"
    context_origin: Literal["server_retrieval", "authorized_workflow_artifacts"] = (
        "server_retrieval"
    )
