"""Versioned bounded-workflow contracts; artifacts never become clinical records."""

from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from mage_med_contracts.agents import (
    AgentInput,
    ClinicalContextResult,
    MedicalEvidenceResult,
    VerificationAgentResult,
)
from mage_med_contracts.agents import AgentName as AgentName
from mage_med_contracts.generation import SynthesisResponse
from mage_med_contracts.intelligence import ClinicalReviewPacket
from mage_med_contracts.mcp import McpToolName, McpToolOutput
from mage_med_contracts.reference_evidence import (
    ReferenceRetrievalRequest,
    ReferenceRetrievalResponse,
)
from mage_med_contracts.reference_workflow import ReferenceWorkflowOptions
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import (
    VerificationClaim,
    VerificationReport,
    VerificationRequest,
)


class HarnessContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExecutionStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ToolName(StrEnum):
    STRUCTURED = "read_structured_records"
    TEXT = "read_clinical_notes"
    RETRIEVAL = "retrieve_evidence"
    REFERENCE = "read_reference_evidence"
    MCP_SUMMARY = "get_patient_summary"
    MCP_OBSERVATIONS = "get_patient_observations"
    MCP_NOTES = "get_patient_notes"
    MCP_GRAPH = "query_patient_knowledge_graph"
    MCP_EVIDENCE = "search_clinical_evidence"
    VERIFY = "verify_evidence"


class OperationName(StrEnum):
    SYNTHESIZE = "generate_clinical_synthesis"
    COMPOSE = "compose_clinician_review_packet"


class ExecutionPolicy(HarnessContract):
    max_steps: int = Field(default=16, ge=1, le=64)
    max_tool_calls: int = Field(default=8, ge=0, le=32)
    max_tokens: int = Field(default=4096, ge=0, le=16384)
    timeout_seconds: float = Field(default=30, gt=0, le=600)
    step_timeout_seconds: float = Field(default=5, gt=0, le=180)
    retry_limit: int = Field(default=1, ge=0, le=3)


class WorkflowContext(HarnessContract):
    reference_request: ReferenceRetrievalRequest | None = None
    schema_version: Literal["1.0.0"] = "1.0.0"
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    actor_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$")
    purpose: Literal["research_review"] = "research_review"
    synthetic: bool
    as_of: AwareDatetime
    source_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    agent_input: AgentInput = Field(default_factory=AgentInput)


class ToolPermission(HarnessContract):
    tool: ToolName
    agent: AgentName | None = None
    operation: Literal["read"] = "read"
    purpose: Literal["research_review"] = "research_review"
    max_calls: int = Field(default=4, ge=1, le=32)

    @model_validator(mode="after")
    def agent_allowlist(self) -> "ToolPermission":
        allowed = {
            AgentName.CONTEXT: {
                ToolName.MCP_SUMMARY,
                ToolName.MCP_OBSERVATIONS,
                ToolName.MCP_NOTES,
                ToolName.STRUCTURED,
            },
            AgentName.MEDICAL_EVIDENCE: {
                ToolName.MCP_GRAPH,
                ToolName.MCP_EVIDENCE,
                ToolName.REFERENCE,
            },
            AgentName.VERIFICATION: {ToolName.VERIFY},
        }
        if self.agent is not None and self.tool not in allowed[self.agent]:
            raise ValueError("tool is outside the agent capability")
        return self


class AgentTask(HarnessContract):
    task_id: UUID
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    agent: AgentName
    step_id: str
    purpose: Literal["research_review"] = "research_review"
    input_evidence_ids: list[UUID] = Field(default_factory=list, max_length=128)
    remaining_tokens: int = Field(ge=0)
    as_of: AwareDatetime | None = None
    deadline_at: AwareDatetime | None = None
    agent_input: AgentInput = Field(default_factory=AgentInput)


class ReviewHistoryEntry(HarnessContract):
    review_id: UUID
    workflow_id: UUID
    patient_id: UUID
    reviewer_id: str
    decision: Literal["APPROVE", "REJECT", "REQUEST_REVISION"]
    comment: str = Field(max_length=4096)
    decided_at: AwareDatetime
    report_id: UUID
    artifact_sha256: str
    revision_of: UUID | None = None
    scope: Literal["research_packet_only_no_clinical_record_promotion"] = (
        "research_packet_only_no_clinical_record_promotion"
    )


class StepArtifact(HarnessContract):
    reference_retrieval: ReferenceRetrievalResponse | None = None
    review_event: ReviewHistoryEntry | None = None
    evidence: list[RetrievedEvidence] = Field(default_factory=list, max_length=128)
    claims: list[VerificationClaim] = Field(default_factory=list, max_length=64)
    model_generated: bool = False
    assertion_class: Literal["extracted", "model_inferred", "hypothesized"] = "extracted"
    tokens_used: int = Field(default=0, ge=0, le=16384)
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"
    mcp_output: McpToolOutput | None = None
    verification_report: VerificationReport | None = None
    verification_request: VerificationRequest | None = None
    synthesis: SynthesisResponse | None = None
    review_packet: ClinicalReviewPacket | None = None
    agent_output: (
        Annotated[
            ClinicalContextResult | MedicalEvidenceResult | VerificationAgentResult,
            Field(discriminator="agent"),
        ]
        | None
    ) = None

    @model_validator(mode="after")
    def separate_inference(self) -> "StepArtifact":
        if (
            isinstance(self.agent_output, MedicalEvidenceResult)
            and self.agent_output.corpus == "external_reference"
        ):
            response = self.reference_retrieval
            if response is None or self.agent_output.reference_evidence_ids != [
                r.evidence_id for r in response.results
            ]:
                raise ValueError("reference agent citations do not match authentic retrieval")
        if self.model_generated and self.assertion_class == "extracted":
            raise ValueError("model artifacts require an explicitly nonconfirmed inference class")
        if (
            self.synthesis is not None or self.review_packet is not None
        ) and not self.model_generated:
            raise ValueError(
                "synthesis and review packets must retain their generated-content label"
            )
        if self.agent_output is not None and (
            set(self.agent_output.evidence_ids) != {item.evidence_id for item in self.evidence}
            or set(self.agent_output.claim_ids) != {claim.claim_id for claim in self.claims}
        ):
            raise ValueError("agent output does not match its artifact")
        if isinstance(self.agent_output, ClinicalContextResult):
            output = self.agent_output
            evidence = {item.evidence_id: item for item in self.evidence}
            claims = {claim.claim_id: claim for claim in self.claims}
            if len(output.timeline) != len(evidence) or {
                row.evidence_id for row in output.timeline
            } != set(evidence):
                raise ValueError("timeline does not match evidence")
            known = []
            unknown = False
            for row in output.timeline:
                item = evidence[row.evidence_id]
                claim = claims.get(row.claim_id)
                if (
                    (row.timestamp, row.record_type, row.source_locator)
                    != (item.timestamp, item.source.record_type, item.source.source_locator)
                    or claim is None
                    or row.evidence_id not in claim.citations
                ):
                    raise ValueError("timeline source fields do not match")
                if row.timestamp is None:
                    unknown = True
                else:
                    when = boundary(row.timestamp)
                    if unknown or when > output.as_of:
                        raise ValueError("timeline temporal scope is inconsistent")
                    known.append(when)
            if known != sorted(known):
                raise ValueError("timeline is not chronological")
        if (
            isinstance(self.agent_output, VerificationAgentResult)
            and self.agent_output.report != self.verification_report
        ):
            raise ValueError("agent report does not match the verification artifact")
        return self


class AgentResult(StepArtifact):
    task_id: UUID
    workflow_id: UUID
    patient_id: UUID
    agent: AgentName


class WorkflowState(HarnessContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    context: WorkflowContext
    revision_of: UUID | None = None
    workflow_name: str
    workflow_version: str
    definition_sha256: str
    idempotency_key: UUID
    request_sha256: str
    policy: ExecutionPolicy
    status: ExecutionStatus = ExecutionStatus.PENDING
    revision: int = Field(default=0, ge=0)
    next_step: int = Field(default=0, ge=0)
    steps_used: int = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    tokens_used: int = Field(default=0, ge=0)
    tokens_reserved: int = Field(default=0, ge=0)
    token_usage_status: Literal["not_used", "complete", "incomplete"] = "not_used"
    permission_calls: dict[str, int] = Field(default_factory=dict)
    created_at: AwareDatetime
    updated_at: AwareDatetime
    deadline_at: AwareDatetime | None = None
    error_code: str | None = None


class WorkflowPage(HarnessContract):
    items: list[WorkflowState]
    total: int
    limit: int
    offset: int


class ExecutionTrace(HarnessContract):
    workflow_id: UUID
    trace_id: UUID
    sequence: int = Field(ge=1)
    timestamp: AwareDatetime
    event: Literal[
        "created",
        "state_changed",
        "tool_started",
        "tool_finished",
        "agent_started",
        "agent_finished",
        "retry",
        "checkpoint",
        "policy_denied",
        "review_accepted",
        "review_rejected",
        "review_revision_requested",
        "interrupted",
        "mcp_discovered",
        "mcp_client_call",
        "mcp_server_call",
        "a2a_discovered",
        "a2a_submitted",
        "a2a_input_required",
        "a2a_resumed",
        "a2a_task_status",
        "a2a_completed",
        "a2a_cancelled",
        "a2a_failed",
        "operation_started",
        "operation_finished",
        "operation_failed",
    ]
    state: ExecutionStatus
    step_id: str | None = None
    agent: AgentName | None = None
    tool: ToolName | None = None
    attempt: int | None = None
    error_code: str | None = None
    elapsed_ms: float | None = Field(default=None, ge=0)
    artifact_sha256: str | None = None
    actor_sha256: str | None = None
    mcp_tool: McpToolName | None = None
    protocol_version: str | None = None
    transport: Literal["mcp_streamable_http", "a2a_jsonrpc"] | None = None
    a2a_task_id: UUID | None = None
    a2a_message_id: UUID | None = None
    mcp_call_id: UUID | None = None
    retrieval_elapsed_ms: float | None = Field(default=None, ge=0)
    retrieval_index_id: UUID | None = None
    retrieval_mode: Literal["vector_only", "graph_only", "hybrid"] | None = None
    a2a_state: str | None = None
    operation: OperationName | None = None


class ReviewRequest(HarnessContract):
    review_id: UUID
    workflow_id: UUID
    patient_id: UUID
    report_id: UUID
    status: Literal["pending", "accepted", "rejected", "revision_requested"] = "pending"
    requested_at: AwareDatetime
    decided_at: AwareDatetime | None = None
    decided_by: str | None = None
    comment: str = Field(default="", max_length=4096)
    scope: Literal["research_packet_only_no_clinical_record_promotion"] = (
        "research_packet_only_no_clinical_record_promotion"
    )


class WorkflowView(HarnessContract):
    state: WorkflowState
    review: ReviewRequest | None = None
    verification: VerificationReport | None = None
    review_packet: ClinicalReviewPacket | None = None


class CreateWorkflowRequest(HarnessContract):
    revision_of: UUID | None = None
    workflow_name: Literal[
        "source_review",
        "mcp_source_review",
        "clinical_context",
        "medical_evidence",
        "verification",
        "three_agent_review",
        "clinical_intelligence",
        "clinical_intelligence_reference",
    ] = "source_review"
    idempotency_key: UUID
    as_of: AwareDatetime
    agent_input: AgentInput = Field(default_factory=AgentInput)
    clinician_question: str | None = Field(default=None, min_length=1, max_length=512)
    reference_options: ReferenceWorkflowOptions | None = None

    @model_validator(mode="after")
    def intelligence_input(self) -> "CreateWorkflowRequest":
        if self.workflow_name == "clinical_intelligence_reference":
            if self.reference_options is None:
                raise ValueError(
                    "reference-enabled workflow requires explicit corpus authorization scope"
                )
        elif self.reference_options is not None:
            raise ValueError("reference options require the reference-enabled workflow")
        if self.workflow_name in {"clinical_intelligence", "clinical_intelligence_reference"}:
            if self.clinician_question is None:
                raise ValueError("clinical intelligence requires a clinician question")
            validated = AgentInput(query=self.clinician_question)
            if self.agent_input not in (AgentInput(), validated):
                raise ValueError("clinical intelligence requires server-owned agent input")
            object.__setattr__(self, "agent_input", validated)
        elif self.clinician_question is not None:
            raise ValueError("clinician question is specific to the clinical intelligence workflow")
        return self


class ReviewDecision(HarnessContract):
    review_id: UUID
    decision: Literal["accept", "reject", "APPROVE", "REJECT", "REQUEST_REVISION"]
    comment: str = Field(default="", max_length=4096)

    @model_validator(mode="after")
    def valid_comment(self) -> "ReviewDecision":
        if "\x00" in self.comment or (
            self.decision in {"APPROVE", "REJECT", "REQUEST_REVISION"} and not self.comment.strip()
        ):
            raise ValueError("review decisions require a nonblank comment")
        return self
