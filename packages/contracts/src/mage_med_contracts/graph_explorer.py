"""Bounded source-checked graph inspection, distinct from retrieval contracts."""

from datetime import date
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Tier = Literal[
    "temporal_patient_facts",
    "biomedical_concepts",
    "evidence_reference_provenance",
    "nonconfirmed_hypotheses_inference_runs",
]


class ExplorerContract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GraphExploreRequest(ExplorerContract):
    limit: int = Field(default=80, ge=1, le=200, strict=True)
    center: UUID | None = None
    hops: int = Field(default=1, ge=1, le=2, strict=True)
    encounter_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    tiers: list[Tier] = Field(default_factory=list, max_length=4)
    relationships: list[str] = Field(default_factory=list, max_length=12)
    include_reference: bool = True
    corpus_id: str = Field(
        default="medlineplus-diabetes", pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$"
    )
    corpus_version: str = Field(default="1.0.0", min_length=1, max_length=128)
    workflow_id: UUID | None = None

    @model_validator(mode="after")
    def bounds(self) -> "GraphExploreRequest":
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("invalid_time_window")
        allowed = {
            "HAS_ENCOUNTER",
            "HAS_OBSERVATION",
            "HAS_CONDITION",
            "HAS_MEDICATION",
            "HAS_NOTE",
            "MENTIONS_CONCEPT",
            "MAPS_TO",
            "ASSOCIATED_WITH",
            "SUPPORTED_BY",
            "CONTRADICTED_BY",
            "DERIVED_FROM",
        }
        if not set(self.relationships) <= allowed:
            raise ValueError("unknown_relationship_filter")
        return self


class ExplorerNode(ExplorerContract):
    id: UUID
    kind: str
    tier: Tier
    label: str
    assertion_type: str
    verification_status: str
    event_time: str | None = None
    source_artifact_id: UUID
    patient_source_id: UUID | None = None
    note_id: UUID | None = None
    properties: dict[str, Any]
    source_details: dict[str, Any] = Field(default_factory=dict)


class ExplorerEdge(ExplorerContract):
    id: UUID
    source: UUID
    target: UUID
    relationship_type: str
    assertion_type: str
    verification_status: str
    provenance_id: UUID
    source_artifact_id: UUID
    properties: dict[str, Any]
    causal: Literal[False] = False


class ExplorerPath(ExplorerContract):
    id: str
    evidence_id: str
    basis: Literal[
        "patient_reference_traversal", "reference_retrieval", "patient_retrieval_relationship"
    ]
    node_ids: list[UUID] = Field(min_length=2, max_length=12)
    edge_ids: list[UUID] = Field(min_length=1, max_length=11)


class GraphExploreResponse(ExplorerContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    patient_id: UUID
    synthetic: bool
    status: Literal["available", "degraded", "empty"]
    nodes: list[ExplorerNode] = Field(max_length=200)
    edges: list[ExplorerEdge] = Field(max_length=600)
    paths: list[ExplorerPath] = Field(max_length=160)
    request: GraphExploreRequest
    truncated: bool
    limitations: list[str]
