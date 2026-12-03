"""Versioned contracts for the user-revised three-agent research slice."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from mage_med_contracts.mcp import McpToolName
from mage_med_contracts.reference_evidence import CorpusScope
from mage_med_contracts.retrieval import ClinicalTimestamp
from mage_med_contracts.verification import EvidenceReference, VerificationClaim, VerificationReport


class AgentName(StrEnum):
    CONTEXT = "clinical_context_agent"
    MEDICAL_EVIDENCE = "medical_evidence_agent"
    VERIFICATION = "verification_agent"
    # Source compatibility only: these aliases do not register additional agents.
    STRUCTURED = CONTEXT
    TEXT = CONTEXT
    EVIDENCE = MEDICAL_EVIDENCE

    @classmethod
    def _missing_(cls, value: object) -> "AgentName | None":
        return {
            "structured_clinical_data_agent": cls.CONTEXT,
            "clinical_text_agent": cls.CONTEXT,
            "evidence_agent": cls.MEDICAL_EVIDENCE,
        }.get(str(value))


class AgentContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AgentInput(AgentContract):
    query: str = Field(default="clinical history observations notes", min_length=1, max_length=512)
    focus: VerificationClaim | None = None
    references: list[EvidenceReference] = Field(default_factory=list, max_length=64)
    claims: list[VerificationClaim] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def plain_query(self) -> "AgentInput":
        if not self.query.strip() or "\x00" in self.query:
            raise ValueError("query requires nonempty text")
        self.query.encode("utf-8")
        return self


class AgentRequest(AgentContract):
    schema_version: Literal["2.0.0"] = "2.0.0"
    task_id: UUID
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    as_of: AwareDatetime


class ClinicalContextRequest(AgentRequest):
    agent: Literal[AgentName.CONTEXT] = AgentName.CONTEXT


class MedicalEvidenceRequest(AgentRequest):
    agent: Literal[AgentName.MEDICAL_EVIDENCE] = AgentName.MEDICAL_EVIDENCE
    query: str = Field(min_length=1, max_length=512)
    focus: VerificationClaim | None = None


class VerificationAgentRequest(AgentRequest):
    agent: Literal[AgentName.VERIFICATION] = AgentName.VERIFICATION
    references: list[EvidenceReference] = Field(default_factory=list, max_length=64)
    claims: list[VerificationClaim] = Field(default_factory=list, max_length=32)


class AgentCapability(AgentContract):
    schema_version: Literal["2.0.0", "3.0.0"] = "2.0.0"
    agent: AgentName
    request_schema: str
    result_schema: str
    allowed_mcp_tools: list[McpToolName]
    allowed_local_tools: list[Literal["verify_evidence"]] = Field(default_factory=list)
    max_tool_calls: int = Field(ge=1, le=8)
    max_output_evidence: int = Field(ge=1, le=64)
    timeout_seconds: float = Field(gt=0, le=180)
    retry_limit: Literal[0] = 0
    model_required: Literal[False] = False
    failure_states: list[str]
    review_required: Literal[True] = True
    execution_transport: Literal["local", "a2a_jsonrpc"] = "local"


class TimelineFact(AgentContract):
    evidence_id: UUID
    claim_id: str
    timestamp: ClinicalTimestamp | None
    record_type: str
    source_locator: str
    # Text/facts remain in the cited outer artifact, avoiding another mutable copy.
    interpretation: Literal["exact_source_content_no_diagnosis"] = (
        "exact_source_content_no_diagnosis"
    )


class AgentOutput(AgentRequest):
    status: Literal["completed", "abstained", "rejected"]
    evidence_ids: list[UUID] = Field(max_length=64)
    claim_ids: list[str] = Field(max_length=64)
    missing_information: list[str] = Field(default_factory=list, max_length=64)
    limitations: list[str] = Field(default_factory=list, max_length=16)
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"


class ClinicalContextResult(AgentOutput):
    agent: Literal[AgentName.CONTEXT] = AgentName.CONTEXT
    timeline: list[TimelineFact] = Field(max_length=24)
    summary_kind: Literal["chronological_source_index"] = "chronological_source_index"


class MedicalEvidenceResult(AgentOutput):
    reference_scope: CorpusScope | None = None
    reference_evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    agent: Literal[AgentName.MEDICAL_EVIDENCE] = AgentName.MEDICAL_EVIDENCE
    query: str = Field(min_length=1, max_length=512)
    focus: VerificationClaim | None = None
    corpus: Literal["patient_clinical_records_and_notes", "external_reference"] = (
        "patient_clinical_records_and_notes"
    )
    supporting: list[UUID] = Field(default_factory=list)
    potentially_contradictory: list[UUID] = Field(default_factory=list)
    unassessed: list[UUID] = Field(default_factory=list)
    contradiction_rule_ids: list[str] = Field(default_factory=list)
    stance_basis: Literal["exact_correspondence_and_conservative_rules"] = (
        "exact_correspondence_and_conservative_rules"
    )

    @model_validator(mode="after")
    def evidence_groups(self) -> "MedicalEvidenceResult":
        if self.corpus == "external_reference":
            if (
                self.reference_scope is None
                or self.evidence_ids
                or self.claim_ids
                or (self.status == "completed" and not self.reference_evidence_ids)
            ):
                raise ValueError("reference agent output must not masquerade as patient evidence")
        elif self.reference_scope is not None or self.reference_evidence_ids:
            raise ValueError("patient-only agent result cannot carry reference citations")
        ids = set(self.evidence_ids)
        if any(
            not set(group) <= ids
            for group in (self.supporting, self.potentially_contradictory, self.unassessed)
        ):
            raise ValueError("stance references evidence outside the result")
        assessed = set(self.supporting) | set(self.potentially_contradictory)
        if assessed & set(self.unassessed) or assessed | set(self.unassessed) != ids:
            raise ValueError("evidence stance coverage is inconsistent")
        return self


class VerificationAgentResult(AgentOutput):
    agent: Literal[AgentName.VERIFICATION] = AgentName.VERIFICATION
    report: VerificationReport

    @model_validator(mode="after")
    def report_scope(self) -> "VerificationAgentResult":
        if self.report.patient_id != self.patient_id:
            raise ValueError("verification report is outside scope")
        if self.status != ("rejected" if self.report.outcome == "rejected" else "completed"):
            raise ValueError("verification status does not match the report")
        return self
