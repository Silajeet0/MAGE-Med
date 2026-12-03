"""Clinician-review packet: derived information, never a confirmed clinical record."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from mage_med_contracts.agents import (
    ClinicalContextResult,
    MedicalEvidenceResult,
    VerificationAgentResult,
)
from mage_med_contracts.generation import SynthesisResponse
from mage_med_contracts.reference_workflow import UnifiedEvidencePackage
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import VerificationIssue, VerificationReport


class ClinicalReviewPacket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal["1.0.0"] = "1.0.0"
    evidence_package: UnifiedEvidencePackage | None = None
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    clinician_question: str = Field(min_length=1, max_length=512)
    purpose: Literal["research_review"] = "research_review"
    synthetic: bool
    as_of: AwareDatetime
    source_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    clinical_context: ClinicalContextResult
    medical_evidence: MedicalEvidenceResult
    generation: SynthesisResponse
    verification_agent: VerificationAgentResult
    verification: VerificationReport
    evidence: list[RetrievedEvidence] = Field(min_length=1, max_length=64)
    missing_information: list[str] = Field(max_length=128)
    unsupported_claim_ids: list[str] = Field(max_length=64)
    human_review_claim_ids: list[str] = Field(max_length=64)
    verification_warnings: list[VerificationIssue] = Field(max_length=256)
    model_generated: Literal[True] = True
    assertion_class: Literal["model_inferred"] = "model_inferred"
    review_required: Literal[True] = True
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"

    @model_validator(mode="after")
    def scope_and_sources(self) -> "ClinicalReviewPacket":
        if self.evidence_package is not None:
            package = self.evidence_package
            ref_ids = {r.evidence_id for r in package.external_reference_evidence}
            if self.medical_evidence.corpus != "external_reference" or (
                set(self.medical_evidence.reference_evidence_ids) != ref_ids
                or not set(self.generation.reference_context_evidence_ids) <= ref_ids
            ):
                raise ValueError("reference agent/generation citations must match the package")
            if (
                self.generation.evidence_package != package
                or self.generation.reference_analysis is None
                or (
                    self.verification.reference_report is None
                    or self.verification.reference_report.reference_integrity != "passed"
                )
                or any(
                    r.patient_id != self.patient_id
                    for r in package.structured_patient_facts + package.clinical_note_evidence
                )
            ):
                raise ValueError("mixed evidence packet scope or verification mismatch")
        for output in (self.clinical_context, self.medical_evidence, self.verification_agent):
            if (output.patient_id, output.workflow_id, output.trace_id, output.as_of) != (
                self.patient_id,
                self.workflow_id,
                self.trace_id,
                self.as_of,
            ):
                raise ValueError("agent artifact outside packet scope")
        ids = {item.evidence_id for item in self.evidence}
        if any(
            not set(output.evidence_ids) <= ids
            for output in (self.clinical_context, self.medical_evidence, self.verification_agent)
        ):
            raise ValueError("agent source selection is absent from packet")
        if len(ids) != len(self.evidence) or any(
            item.patient_id != self.patient_id
            or item.synthetic != self.synthetic
            or (item.timestamp is not None and boundary(item.timestamp) > self.as_of)
            for item in self.evidence
        ):
            raise ValueError("packet evidence scope or identity mismatch")
        if (
            self.generation.patient_id != self.patient_id
            or self.generation.synthetic != self.synthetic
            or self.generation.retrieval_source_fingerprint != self.source_snapshot_sha256
            or not set(self.generation.context_evidence_ids) <= ids
            or not set(self.generation.synthesis.supporting_evidence_ids) <= ids
            or self.verification.patient_id != self.patient_id
            or self.verification.reference_integrity != "passed"
            or self.verification_agent.report.reference_integrity != "passed"
        ):
            raise ValueError("packet generation or verification does not match sources")
        if (
            self.unsupported_claim_ids
            != [claim.claim_id for claim in self.verification.claims if claim.outcome == "rejected"]
            or self.human_review_claim_ids
            != [
                claim.claim_id
                for claim in self.verification.claims
                if claim.outcome == "requires_human_review"
            ]
            or self.verification_warnings
            != [issue for issue in self.verification.issues if issue.severity == "warning"]
        ):
            raise ValueError("packet findings do not match verification")
        return self
