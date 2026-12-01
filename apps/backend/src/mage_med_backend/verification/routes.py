"""Read-only patient evidence verification; reports never approve clinical facts."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from mage_med_contracts.verification import VerificationReport, VerificationRequest

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.retrieval.store import RetrievalInputError, RetrievalSourceError
from mage_med_backend.verification.service import VerificationService


def create_verification_router(service: VerificationService) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["verification"])

    @router.post("/patients/{patient_id}/verification", response_model=VerificationReport)
    def verify(
        patient_id: UUID, request: VerificationRequest, patient_scope: PatientScopeHeader = None
    ) -> VerificationReport:
        enforce_patient_scope(patient_id, patient_scope)
        try:
            return service.verify(patient_id, request)
        except ClinicalDataNotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RetrievalInputError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RetrievalSourceError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    return router
