"""Authenticated local PoC control API; no workflow-supplied code or clinical writes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mage_med_contracts.agents import AgentCapability
from mage_med_contracts.harness import (
    CreateWorkflowRequest,
    ExecutionStatus,
    ExecutionTrace,
    ReviewDecision,
    ReviewHistoryEntry,
    StepArtifact,
    WorkflowPage,
    WorkflowState,
    WorkflowView,
)

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.config import Settings
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.retrieval.store import RetrievalInputError, RetrievalSourceError


def create_harness_router(
    service: HarnessService, settings: Settings, *, collection: str = "workflows"
) -> APIRouter:
    def authorize(request: Request) -> str:
        principal = request.state.principal
        return str(principal.user_id)

    Actor = Annotated[str, Depends(authorize)]
    router = APIRouter(prefix="/api/v1/patients/{patient_id}/" + collection, tags=["harness"])

    def scope(patient_id: UUID, header: UUID | None) -> None:
        if header is None:
            raise HTTPException(403, "explicit patient scope required")
        enforce_patient_scope(patient_id, header)

    @router.get("/agents", response_model=list[AgentCapability])
    def agents(
        patient_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> list[AgentCapability]:
        scope(patient_id, patient_scope)
        service.sources.snapshot(patient_id)
        return service.agent_capabilities

    @router.get("/pending-reviews", response_model=list[WorkflowView])
    def pending_reviews(
        patient_id: UUID,
        actor: Actor,
        patient_scope: PatientScopeHeader = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> list[WorkflowView]:
        scope(patient_id, patient_scope)
        return service.store.pending(patient_id, limit=limit, offset=offset)

    @router.get("", response_model=WorkflowPage)
    def list_runs(
        patient_id: UUID,
        actor: Actor,
        patient_scope: PatientScopeHeader = None,
        status: ExecutionStatus | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> WorkflowPage:
        scope(patient_id, patient_scope)
        return service.store.list_runs(patient_id, status=status, limit=limit, offset=offset)

    @router.post("", response_model=WorkflowState)
    def create(
        patient_id: UUID,
        request: CreateWorkflowRequest,
        http_request: Request,
        actor: Actor,
        patient_scope: PatientScopeHeader = None,
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        try:
            state = service.create(patient_id, request, actor_id=actor)
            http_request.state.workflow_id = state.context.workflow_id
            return state
        except ClinicalDataNotFound as exc:
            raise HTTPException(404, "patient was not found") from exc
        except (RetrievalInputError, RetrievalSourceError) as exc:
            raise HTTPException(409, "canonical sources unavailable for workflow") from exc

    @router.get("/{workflow_id}", response_model=WorkflowView)
    def get(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowView:
        scope(patient_id, patient_scope)
        return service.store.view(patient_id, workflow_id)

    @router.post("/{workflow_id}/execute", response_model=WorkflowState)
    async def execute(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        return await service.harness.execute(patient_id, workflow_id)

    @router.post("/{workflow_id}/start", response_model=WorkflowState, status_code=202)
    async def start(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        return await service.harness.start(patient_id, workflow_id)

    @router.get("/{workflow_id}/status", response_model=WorkflowState)
    def status(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        return service.store.get(patient_id, workflow_id)

    @router.get("/{workflow_id}/result", response_model=WorkflowView)
    def result(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowView:
        scope(patient_id, patient_scope)
        view = service.store.view(patient_id, workflow_id)
        if view.state.status in {"PENDING", "RUNNING", "VERIFYING"}:
            raise HTTPException(409, "workflow result is not ready; inspect status")
        return view

    @router.post("/{workflow_id}/cancel", response_model=WorkflowState)
    async def cancel(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        # Task cancellation must run in the same event loop as execution.
        return service.harness.cancel(patient_id, workflow_id)

    @router.get("/{workflow_id}/trace", response_model=list[ExecutionTrace])
    def trace(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> list[ExecutionTrace]:
        scope(patient_id, patient_scope)
        return service.store.traces(patient_id, workflow_id)

    @router.get("/{workflow_id}/artifacts", response_model=list[StepArtifact])
    def artifacts(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> list[StepArtifact]:
        scope(patient_id, patient_scope)
        return service.store.artifacts(patient_id, workflow_id)

    @router.get("/{workflow_id}/review-history", response_model=list[ReviewHistoryEntry])
    def review_history(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> list[ReviewHistoryEntry]:
        scope(patient_id, patient_scope)
        return service.store.history(patient_id, workflow_id)

    @router.get("/{workflow_id}/audit", response_model=list[ExecutionTrace])
    def audit(
        patient_id: UUID, workflow_id: UUID, actor: Actor, patient_scope: PatientScopeHeader = None
    ) -> list[ExecutionTrace]:
        scope(patient_id, patient_scope)
        return service.store.traces(patient_id, workflow_id)

    @router.post("/{workflow_id}/review", response_model=WorkflowState)
    async def review(
        patient_id: UUID,
        workflow_id: UUID,
        request: ReviewDecision,
        actor: Actor,
        patient_scope: PatientScopeHeader = None,
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        return await service.harness.review(patient_id, workflow_id, request, actor_id=actor)

    return router
