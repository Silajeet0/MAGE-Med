"""Thin evidence-retrieval API; no generation or clinical actions."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from mage_med_contracts.retrieval import RetrievalRequest, RetrievalResponse

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.embeddings.service import EmbeddingNotFound
from mage_med_backend.retrieval.service import RetrievalService
from mage_med_backend.retrieval.store import RetrievalInputError, RetrievalSourceError


def create_retrieval_router(service: RetrievalService) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["retrieval"])

    @router.post(
        "/patients/{patient_id}/retrieval",
        response_model=RetrievalResponse,
        responses={503: {"model": RetrievalResponse}},
    )
    def retrieve(
        patient_id: UUID, request: RetrievalRequest, patient_scope: PatientScopeHeader = None
    ) -> RetrievalResponse | JSONResponse:
        enforce_patient_scope(patient_id, patient_scope)
        try:
            result = service.retrieve(patient_id, request)
        except (ClinicalDataNotFound, EmbeddingNotFound) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RetrievalInputError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RetrievalSourceError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if result.status == "unavailable":
            return JSONResponse(status_code=503, content=result.model_dump(mode="json"))
        return result

    return router
