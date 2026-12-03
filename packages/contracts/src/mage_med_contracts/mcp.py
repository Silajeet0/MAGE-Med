"""Bounded tool schemas and workflow-scoped transport metadata, version 1.0.0."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from mage_med_contracts.clinical_data import NotePage, ObservationPage, PatientDetail
from mage_med_contracts.reference_evidence import (
    CorpusScope,
    ReferenceRetrievalRequest,
    ReferenceRetrievalResponse,
)
from mage_med_contracts.retrieval import (
    ClinicalTimestamp,
    RetrievalResponse,
    RetrievedEvidence,
    boundary,
)


class McpToolName(StrEnum):
    SUMMARY = "get_patient_summary"
    OBSERVATIONS = "get_patient_observations"
    NOTES = "get_patient_notes"
    GRAPH = "query_patient_knowledge_graph"
    EVIDENCE = "search_clinical_evidence"


class McpContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PatientToolInput(McpContract):
    patient_id: UUID
    limit: StrictInt = Field(default=4, ge=1, le=8)


class EvidenceToolInput(PatientToolInput):
    reference_request: ReferenceRetrievalRequest | None = None
    query: str = Field(min_length=1, max_length=512)
    date_from: ClinicalTimestamp | None = None
    date_to: ClinicalTimestamp | None = None

    @model_validator(mode="after")
    def validate_query(self) -> "EvidenceToolInput":
        if self.reference_request is not None and (
            self.query != self.reference_request.query
            or self.date_from is not None
            or self.date_to is not None
            or self.reference_request.top_k > self.limit
        ):
            raise ValueError(
                "reference search requires its own bounded public query and time semantics"
            )
        if not self.query.strip() or "\x00" in self.query:
            raise ValueError("query requires nonempty text")
        self.query.encode("utf-8")
        if (
            self.date_from
            and self.date_to
            and boundary(self.date_from) > boundary(self.date_to, end=True)
        ):
            raise ValueError("temporal interval is reversed")
        return self


INPUT_MODELS: dict[McpToolName, type[PatientToolInput]] = {
    McpToolName.SUMMARY: PatientToolInput,
    McpToolName.OBSERVATIONS: PatientToolInput,
    McpToolName.NOTES: PatientToolInput,
    McpToolName.GRAPH: EvidenceToolInput,
    McpToolName.EVIDENCE: EvidenceToolInput,
}


class McpGrant(McpContract):
    corpus_scope: CorpusScope | None = None
    version: Literal["1.0.0"] = "1.0.0"
    audience: Literal["mage-med-clinical-context"] = "mage-med-clinical-context"
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    purpose: Literal["research_review"] = "research_review"
    tools: list[McpToolName] = Field(min_length=1, max_length=5)
    expires_at: int


class McpToolOutput(McpContract):
    reference_retrieval: ReferenceRetrievalResponse | None = None
    schema_version: Literal["1.0.0"] = "1.0.0"
    tool: McpToolName
    workflow_id: UUID
    patient_id: UUID
    trace_id: UUID
    synthetic: bool
    source_snapshot_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    coverage: Literal["bounded_partial_context"] = "bounded_partial_context"
    evidence: list[RetrievedEvidence] = Field(max_length=8)
    summary: PatientDetail | None = None
    observations: ObservationPage | None = None
    notes: NotePage | None = None
    retrieval: RetrievalResponse | None = None
    review_status: Literal["pending_clinician_review"] = "pending_clinician_review"

    @model_validator(mode="after")
    def scoped_output(self) -> "McpToolOutput":
        if self.reference_retrieval is not None:
            if (
                self.tool != McpToolName.EVIDENCE
                or self.evidence
                or any(
                    v is not None
                    for v in (self.summary, self.observations, self.notes, self.retrieval)
                )
            ):
                raise ValueError("reference search must remain distinct from patient evidence")
            return self
        if any(item.patient_id != self.patient_id for item in self.evidence):
            raise ValueError("evidence is outside scope")
        expected = {
            McpToolName.SUMMARY: "summary",
            McpToolName.OBSERVATIONS: "observations",
            McpToolName.NOTES: "notes",
            McpToolName.GRAPH: "retrieval",
            McpToolName.EVIDENCE: "retrieval",
        }[self.tool]
        for field in ("summary", "observations", "notes", "retrieval"):
            value = getattr(self, field)
            if (value is not None) != (field == expected):
                raise ValueError("output does not match the tool")
            if value is not None and value.patient_id != self.patient_id:
                raise ValueError("payload is outside scope")
        nested: list[UUID] = []
        if self.observations:
            nested.extend(item.patient_id for item in self.observations.items)
        if self.notes:
            nested.extend(item.patient_id for item in self.notes.items)
        if self.retrieval:
            nested.extend(item.patient_id for item in self.retrieval.results)
        if any(patient_id != self.patient_id for patient_id in nested):
            raise ValueError("nested payload is outside scope")
        if any(
            relation.patient_id != self.patient_id
            for item in self.evidence
            for relation in item.graph_relationships
        ):
            raise ValueError("graph relationship is outside scope")
        return self
