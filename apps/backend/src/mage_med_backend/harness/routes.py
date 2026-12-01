"""Authenticated local PoC control API; no workflow-supplied code or clinical writes."""

import hmac
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from mage_med_contracts.agents import AgentCapability
from mage_med_contracts.harness import (
    CreateWorkflowRequest,
    ExecutionTrace,
    ReviewDecision,
    StepArtifact,
    WorkflowState,
    WorkflowView,
)

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.config import Settings
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.retrieval.store import RetrievalInputError, RetrievalSourceError


def create_harness_router(service: HarnessService, settings: Settings) -> APIRouter:
    def authorize(authorization: Annotated[str | None, Header()] = None) -> str:
        if settings.harness_api_token is None:
            raise HTTPException(503, "harness authentication is not configured")
        expected = "Bearer " + settings.harness_api_token.get_secret_value()
        if authorization is None or not hmac.compare_digest(
            authorization.encode(), expected.encode()
        ):
            raise HTTPException(
                401,
                "valid local harness credentials required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return settings.harness_actor_id

    Actor = Annotated[str, Depends(authorize)]
    router = APIRouter(prefix="/api/v1/patients/{patient_id}/workflows", tags=["harness"])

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

    @router.post("", response_model=WorkflowState)
    def create(
        patient_id: UUID,
        request: CreateWorkflowRequest,
        actor: Actor,
        patient_scope: PatientScopeHeader = None,
    ) -> WorkflowState:
        scope(patient_id, patient_scope)
        try:
            return service.create(patient_id, request, actor_id=actor)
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
