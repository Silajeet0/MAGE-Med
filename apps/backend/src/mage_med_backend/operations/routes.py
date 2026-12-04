"""Existing local account and patient grant policy protects operational projections."""

from uuid import UUID

from fastapi import APIRouter, Query
from mage_med_contracts.operations import OperationsSummary, WorkflowObservation

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.operations.service import OperationsService


def operations_router(service: OperationsService) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{patient_id}", tags=["operations"])

    @router.get("/operations", response_model=OperationsSummary)
    def summary(
        patient_id: UUID,
        patient_scope: PatientScopeHeader = None,
        hours: int = Query(default=24, ge=1, le=720),
    ) -> OperationsSummary:
        enforce_patient_scope(patient_id, patient_scope)
        return service.summary(patient_id, hours)

    @router.get("/runs/{workflow_id}/lineage", response_model=WorkflowObservation)
    def lineage(
        patient_id: UUID, workflow_id: UUID, patient_scope: PatientScopeHeader = None
    ) -> WorkflowObservation:
        enforce_patient_scope(patient_id, patient_scope)
        return service.observation(patient_id, workflow_id)

    return router
