"""Patient-gated synthesis endpoints with explicit safe failure responses."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from mage_med_contracts.generation import LLMAvailability, SynthesisRequest, SynthesisResponse
from mage_med_generation.provider import LLMError

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.embeddings.service import EmbeddingNotFound
from mage_med_backend.generation.service import SynthesisService
from mage_med_backend.retrieval.store import RetrievalInputError, RetrievalSourceError


def create_generation_router(service: SynthesisService) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["generation"])

    @router.get("/llm/status", response_model=LLMAvailability)
    async def availability() -> LLMAvailability:
        return await service.provider.availability()

    @router.post("/patients/{patient_id}/synthesis", response_model=SynthesisResponse)
    async def synthesize(
        patient_id: UUID,
        request: SynthesisRequest,
        http_request: Request,
        patient_scope: PatientScopeHeader = None,
    ) -> SynthesisResponse | JSONResponse:
        enforce_patient_scope(patient_id, patient_scope)
        try:
            return await service.synthesize(patient_id, request)
        except (ClinicalDataNotFound, EmbeddingNotFound) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RetrievalInputError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RetrievalSourceError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except LLMError as exc:
            if exc.code in {"context_limit_exceeded", "context_evidence_too_large"}:
                status = 413
            elif exc.code == "generation_timeout":
                status = 504
            elif exc.code == "sources_changed_during_generation":
                status = 409
            elif exc.code == "no_usable_evidence":
                status = 422
            elif exc.code in {
                "provider_unavailable",
                "model_not_available",
                "model_or_api_unavailable",
                "retrieval_unavailable",
            }:
                status = 503
            else:
                status = 502
            return JSONResponse(
                status_code=status,
                content={
                    "error": {
                        "code": exc.code,
                        "request_id": http_request.state.request_id,
                        "message": "No validated clinical synthesis was produced",
                    }
                },
            )

    return router
