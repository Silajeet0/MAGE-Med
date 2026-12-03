"""Typed bounded A2A delegation; the remote agent receives selected context only."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mage_med_contracts.agents import AgentName
from mage_med_contracts.harness import AgentTask, StepArtifact
from mage_med_contracts.reference_evidence import ReferenceRetrievalRequest

EVIDENCE_TOOLS = ("query_patient_knowledge_graph", "search_clinical_evidence")


class DelegationGrant(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal["1.0.0"] = "1.0.0"
    audience: Literal["mage-med-medical-evidence-a2a"] = "mage-med-medical-evidence-a2a"
    purpose: Literal["research_review"] = "research_review"
    patient_id: UUID
    workflow_id: UUID
    agent_task_id: UUID
    trace_id: UUID
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: int


class EvidenceDelegation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal["1.0.0", "2.0.0"] = "1.0.0"
    mode: Literal["patient", "reference"] = "patient"
    reference_request: ReferenceRetrievalRequest | None = None
    phase: Literal["prepare", "execute"]
    task: AgentTask
    tool_artifacts: dict[str, StepArtifact] = Field(default_factory=dict)

    @model_validator(mode="after")
    def bounded_context(self) -> "EvidenceDelegation":
        task = self.task
        if (
            task.agent != AgentName.MEDICAL_EVIDENCE
            or task.as_of is None
            or task.remaining_tokens != 0
            or task.input_evidence_ids
            or task.agent_input.references
            or task.agent_input.claims
        ):
            raise ValueError("delegation requires a minimized Medical Evidence task")
        if task.agent_input.focus and task.agent_input.focus.patient_id not in {
            None,
            task.patient_id,
        }:
            raise ValueError("focus is outside patient scope")
        if self.mode == "reference":
            if (
                self.schema_version != "2.0.0"
                or self.reference_request is None
                or task.agent_input.query != self.reference_request.query
                or task.agent_input.focus is not None
            ):
                raise ValueError("reference delegation requires a distinct minimized public query")
        elif self.reference_request is not None or self.schema_version != "1.0.0":
            raise ValueError("patient delegation cannot carry reference mode metadata")
        expected = (
            ({EVIDENCE_TOOLS[1]} if self.mode == "reference" else set(EVIDENCE_TOOLS))
            if self.phase == "execute"
            else set()
        )
        if set(self.tool_artifacts) != expected:
            raise ValueError("delegation tools do not match the fixed capability")
        for artifact in self.tool_artifacts.values():
            if self.mode == "reference":
                response = artifact.reference_retrieval
                if (
                    artifact.evidence
                    or artifact.claims
                    or response is None
                    or (
                        response.request != self.reference_request
                        or response.status != "available"
                        or not response.results
                    )
                ):
                    raise ValueError(
                        "reference task accepts only authentic bounded reference context"
                    )
            elif artifact.reference_retrieval is not None:
                raise ValueError("patient-only delegation cannot carry reference artifacts")
            if (
                len(artifact.evidence) > 8
                or len(artifact.claims) > 8
                or artifact.model_generated
                or artifact.tokens_used
                or artifact.agent_output is not None
                or artifact.mcp_output is not None
                or artifact.verification_request is not None
                or artifact.verification_report is not None
                or artifact.synthesis is not None
                or artifact.review_packet is not None
            ):
                raise ValueError("delegated context exceeds its read-only bounds")
            if any(item.patient_id != task.patient_id for item in artifact.evidence) or any(
                claim.patient_id not in {None, task.patient_id} for claim in artifact.claims
            ):
                raise ValueError("delegated content is outside patient scope")
        return self
