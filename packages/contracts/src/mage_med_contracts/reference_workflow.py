"""Typed mixed evidence context and unconfirmed reference-aware synthesis."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from mage_med_contracts.reference import ReferenceContract
from mage_med_contracts.reference_evidence import CorpusScope, ReferenceEvidence
from mage_med_contracts.retrieval import RetrievalMode, RetrievedEvidence, RetrievedRelationship


class ReferenceWorkflowOptions(CorpusScope):
    mode: RetrievalMode = "hybrid"


class EvidenceQuote(ReferenceContract):
    citation_id: str = Field(min_length=1, max_length=64)
    quote: str = Field(min_length=1, max_length=4096)


class ReferenceApplicability(ReferenceContract):
    patient_citation_id: str = Field(pattern=r"^pat:[0-9a-f-]{36}$")
    reference_citation_id: str = Field(pattern=r"^ref:[0-9a-f-]{36}$")
    interpretation: Literal[
        "reference_may_provide_context_for_recorded_finding",
        "applicability_cannot_be_determined_from_supplied_data",
    ]
    status: Literal["unverified_hypothesis"] = "unverified_hypothesis"
    is_diagnosis: Literal[False] = False


class TypedConflict(ReferenceContract):
    first: EvidenceQuote
    second: EvidenceQuote
    status: Literal["potential_conflict_requires_review"] = "potential_conflict_requires_review"


class ReferenceAnalysis(ReferenceContract):
    patient_summary: list[EvidenceQuote] = Field(min_length=1, max_length=1)
    relevant_observations: list[EvidenceQuote] = Field(min_length=1, max_length=2)
    external_evidence: list[EvidenceQuote] = Field(min_length=1, max_length=2)
    candidate_explanations: list[ReferenceApplicability] = Field(max_length=1)
    contradictory_evidence: list[TypedConflict] = Field(max_length=1)
    missing_information: list[str] = Field(max_length=4)
    uncertainty: list[
        Literal[
            "source_content_unverified",
            "limited_retrieval_context",
            "potential_conflicts_unverified",
            "clinical_review_required",
        ]
    ] = Field(min_length=1, max_length=4)
    review_required: Literal[True] = True
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"


class UnifiedEvidencePackage(ReferenceContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    structured_patient_facts: list[RetrievedEvidence] = Field(max_length=32)
    clinical_note_evidence: list[RetrievedEvidence] = Field(max_length=32)
    patient_graph_relationships: list[RetrievedRelationship] = Field(max_length=256)
    external_reference_evidence: list[ReferenceEvidence] = Field(min_length=1, max_length=8)
    contradictory_evidence: list[str] = Field(default_factory=list, max_length=128)
    missing_information: list[str] = Field(max_length=128)
    limitations: list[str] = Field(min_length=1, max_length=128)
    patient_source_fingerprint: str
    patient_citation_prefix: Literal["pat:"] = "pat:"
    reference_citation_prefix: Literal["ref:"] = "ref:"
    context_policy: Literal["reserve_both_patient_modalities_and_reference_v1"] = (
        "reserve_both_patient_modalities_and_reference_v1"
    )


class ReferenceClaimCheck(ReferenceContract):
    claim_id: str
    citation_ids: list[str]
    status: Literal["UNSUPPORTED", "INDETERMINATE", "CONTRADICTORY", "NEEDS_HUMAN_REVIEW"]
    source_correspondence: Literal["matched", "not_matched", "not_determined"]
    issue_codes: list[str]


class ReferenceVerificationReport(ReferenceContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    verifier_version: Literal["mixed-evidence-1.0.0"] = "mixed-evidence-1.0.0"
    report_id: UUID
    reference_integrity: Literal["passed", "failed"]
    outcome: Literal["rejected", "requires_human_review"]
    source_checks: dict[str, str]
    claims: list[ReferenceClaimCheck]
    warnings: list[str]
    review_required: Literal[True] = True
    factual_entailment: Literal["requires_human_review"] = "requires_human_review"
