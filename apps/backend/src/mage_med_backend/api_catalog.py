"""Frontend read models using established patient-scoped application boundaries."""

from typing import Literal
from uuid import UUID

from a2a.client import A2ACardResolver
from fastapi import APIRouter, HTTPException, Query
from httpx2 import AsyncClient
from mage_med_contracts import ImportStatus, SourceFormat
from mage_med_contracts.harness import WorkflowView
from mage_med_contracts.retrieval import RetrievedEvidence
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.persistence.models import ImportManifestRecord
from mage_med_backend.retrieval.service import RetrievalService


class ImportSummary(BaseModel):
    import_id: UUID
    dataset_id: str
    dataset_version: str
    source_format: SourceFormat
    status: ImportStatus
    synthetic: bool


class ImportPage(BaseModel):
    items: list[ImportSummary]
    total: int
    limit: int
    offset: int


class GraphNodeSummary(BaseModel):
    id: UUID
    kind: str
    tier: str
    event_time: str | None = None
    assertion_type: str
    source_artifact_id: UUID | None = None


class GraphLinkSummary(BaseModel):
    id: UUID
    source: UUID
    target: UUID
    type: str
    assertion_type: str


class GraphView(BaseModel):
    patient_id: UUID
    nodes: list[GraphNodeSummary]
    links: list[GraphLinkSummary]
    limit: int
    coverage: Literal["bounded_projection"] = "bounded_projection"


class AgentStatus(BaseModel):
    clinical_context: Literal["registered"] = "registered"
    verification: Literal["registered"] = "registered"
    medical_evidence: Literal["available", "unavailable"]
    mcp: Literal["requires_scoped_workflow_invocation"] = "requires_scoped_workflow_invocation"


@secured_service
class CatalogService:
    def __init__(self, retrieval: RetrievalService) -> None:
        self.retrieval = retrieval
        self.engine = retrieval.store.engine

    def list_imports(
        self, *, dataset_id: str | None, status: ImportStatus | None, limit: int, offset: int
    ) -> ImportPage:
        clauses = []
        if dataset_id is not None:
            clauses.append(ImportManifestRecord.dataset_id == dataset_id)
        if status is not None:
            clauses.append(ImportManifestRecord.status == status)
        with Session(self.engine) as session:
            total = (
                session.scalar(
                    select(func.count()).select_from(ImportManifestRecord).where(*clauses)
                )
                or 0
            )
            rows = session.scalars(
                select(ImportManifestRecord)
                .where(*clauses)
                .order_by(ImportManifestRecord.started_at, ImportManifestRecord.internal_id)
                .limit(limit)
                .offset(offset)
            )
            return ImportPage(
                items=[
                    ImportSummary(
                        import_id=UUID(row.internal_id),
                        dataset_id=row.dataset_id,
                        dataset_version=row.dataset_version,
                        source_format=row.source_format,
                        status=row.status,
                        synthetic=row.synthetic,
                    )
                    for row in rows
                ],
                total=total,
                limit=limit,
                offset=offset,
            )

    def graph_view(self, patient_id: UUID, limit: int) -> GraphView:
        self.retrieval.store.snapshot(patient_id)
        try:
            graph = self.retrieval.graph.get_graph_json(patient_id, limit=limit)
        except (Neo4jError, ServiceUnavailable, SessionExpired):
            raise HTTPException(503, "graph unavailable") from None
        try:
            return GraphView.model_validate(
                dict(patient_id=patient_id, nodes=graph["nodes"], links=graph["links"], limit=limit)
            )
        except ValidationError:
            raise HTTPException(503, "graph projection contract invalid") from None

    def evidence(self, patient_id: UUID, evidence_id: UUID) -> RetrievedEvidence:
        evidence = self.retrieval.store.snapshot(patient_id).evidence.get(evidence_id)
        if evidence is None:
            raise HTTPException(404, "evidence not found in patient scope")
        return evidence


def catalog_router(retrieval: RetrievalService, harness: HarnessService) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["catalog"])
    service = CatalogService(retrieval)

    @router.get("/imports", response_model=ImportPage)
    def imports(
        dataset_id: str | None = Query(default=None, max_length=256),
        status: ImportStatus | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> ImportPage:
        return service.list_imports(
            dataset_id=dataset_id, status=status, limit=limit, offset=offset
        )

    @router.get("/patients/{patient_id}/graph", response_model=GraphView)
    def graph(patient_id: UUID, limit: int = Query(default=100, ge=1, le=200)) -> GraphView:
        return service.graph_view(patient_id, limit)

    @router.get("/patients/{patient_id}/evidence/{evidence_id}", response_model=RetrievedEvidence)
    def evidence(patient_id: UUID, evidence_id: UUID) -> RetrievedEvidence:
        return service.evidence(patient_id, evidence_id)

    @router.get("/patients/{patient_id}/reviews", response_model=list[WorkflowView])
    def reviews(
        patient_id: UUID,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> list[WorkflowView]:
        return harness.store.pending(patient_id, limit=limit, offset=offset)

    @router.get("/agents/status", response_model=AgentStatus)
    async def agents() -> AgentStatus:
        try:
            async with AsyncClient(timeout=2, trust_env=False, follow_redirects=False) as client:
                await A2ACardResolver(client, harness.a2a_client.origin).get_agent_card()
            return AgentStatus(medical_evidence="available")
        except Exception:
            return AgentStatus(medical_evidence="unavailable")

    return router
