"""Deterministic reference-integrity reports, never clinical truth certification."""

import json
from typing import Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from mage_med_contracts.reference_workflow import ReferenceVerificationReport
from mage_med_contracts.retrieval import ClinicalTimestamp, RetrievedEvidence, boundary

RecordKind = Literal[
    "encounter", "condition", "observation", "medication_request", "allergy", "clinical_note_chunk"
]


class VerificationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EvidenceReference(VerificationContract):
    evidence_id: UUID
    record_id: UUID
    record_type: RecordKind
    patient_id: UUID | None = None
    source_artifact_id: UUID | None = None
    content_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    artifact_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def from_evidence(cls, evidence: RetrievedEvidence) -> "EvidenceReference":
        return cls.model_validate(
            {
                "evidence_id": evidence.evidence_id,
                "record_id": evidence.source.record_id,
                "record_type": evidence.source.record_type,
                "patient_id": evidence.patient_id,
                "source_artifact_id": evidence.source.source_artifact_id,
                "content_sha256": evidence.source.content_sha256,
                "artifact_sha256": evidence.source.artifact_sha256,
            }
        )


class VerificationClaim(VerificationContract):
    claim_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
    kind: Literal["source_quote", "structured_fact", "interpretation", "hypothesis"] = (
        "interpretation"
    )
    text: str = Field(min_length=1, max_length=8192)
    citations: list[UUID] = Field(default_factory=list, max_length=16)
    patient_id: UUID | None = None
    timestamp: ClinicalTimestamp | None = None
    temporality: Literal["current", "historical", "unspecified"] = "unspecified"
    structured_fact: dict[str, Any] | None = None
    is_diagnosis: bool = False

    @model_validator(mode="after")
    def require_fact(self) -> "VerificationClaim":
        if self.kind == "structured_fact" and not self.structured_fact:
            raise ValueError("structured claims require a nonempty source-value selection")
        if not self.text.strip() or "\x00" in self.text:
            raise ValueError("claim requires nonempty plain text")
        self.text.encode("utf-8")
        json.dumps(self.structured_fact, allow_nan=False)
        return self


class VerificationOptions(VerificationContract):
    as_of: AwareDatetime
    window_start: ClinicalTimestamp | None = None
    window_end: ClinicalTimestamp | None = None
    max_observation_age_days: int | None = Field(default=365, ge=1, le=36500)
    allow_historical_conditions: bool = True
    coverage: Literal["complete_supplied_dataset", "partial", "unknown"] = "unknown"

    @model_validator(mode="after")
    def valid_window(self) -> "VerificationOptions":
        if (
            self.window_start
            and self.window_end
            and boundary(self.window_start) > boundary(self.window_end, end=True)
        ):
            raise ValueError("verification window is reversed")
        return self


class VerificationRequest(VerificationContract):
    options: VerificationOptions
    evidence: list[EvidenceReference] = Field(max_length=128)
    claims: list[VerificationClaim] = Field(max_length=64)


class VerificationIssue(VerificationContract):
    code: str
    severity: Literal["error", "warning"]
    claim_id: str | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)
    rule_id: str | None = None


class SourceVerification(VerificationContract):
    evidence_id: UUID
    status: Literal[
        "available",
        "not_found",
        "wrong_patient",
        "identity_mismatch",
        "version_mismatch",
        "unavailable",
    ]
    source_href: str | None = None
    content_sha256: str | None = None


class ClaimVerification(VerificationContract):
    claim_id: str
    outcome: Literal["rejected", "requires_human_review"]
    reference_integrity: Literal["passed", "failed"]
    source_correspondence: Literal["matched", "not_matched", "not_determined"]
    factual_entailment: Literal["requires_human_review"] = "requires_human_review"
    duplicate_of: str | None = None
    issue_codes: list[str]


class VerificationRuleRun(VerificationContract):
    rule_id: str
    version: str
    status: Literal["run", "failed"]
    finding_count: int = Field(ge=0)


class VerificationReport(VerificationContract):
    reference_report: ReferenceVerificationReport | None = None
    schema_version: Literal["1.0.0"] = "1.0.0"
    verifier_version: Literal["deterministic-evidence-1.0.0"] = "deterministic-evidence-1.0.0"
    report_id: UUID
    patient_id: UUID
    options: VerificationOptions
    context_origin: Literal[
        "caller_declared_selection", "server_retrieval_selection", "versioned_synthetic_fixture"
    ]
    outcome: Literal["rejected", "requires_human_review"]
    reference_integrity: Literal["passed", "failed"]
    factual_entailment: Literal["requires_human_review"] = "requires_human_review"
    human_review_required: Literal[True] = True
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"
    input_sha256: str
    source_snapshot_sha256: str
    sources: list[SourceVerification]
    claims: list[ClaimVerification]
    issues: list[VerificationIssue]
    rules: list[VerificationRuleRun]
