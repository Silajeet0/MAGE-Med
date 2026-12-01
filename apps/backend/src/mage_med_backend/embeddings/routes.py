"""Thin bounded API over local embedding sources, manifests, and search."""

from collections.abc import Callable
from typing import TypeVar
from uuid import UUID

from fastapi import APIRouter, HTTPException
from mage_med_contracts.embeddings import (
    EmbeddingIndexManifest,
    EmbeddingIndexReport,
    EmbeddingModelStatus,
    EmbeddingScope,
    EmbeddingSearchRequest,
    EmbeddingSearchResponse,
    ReferenceDocumentsRequest,
    ReferenceDocumentsResponse,
)
from mage_med_ingestion import ClinicalTextError
from mage_med_retrieval.embedding import EmbeddingInputError, EmbeddingUnavailable
from mage_med_retrieval.index import IndexIncompatible, IndexUnavailable

from mage_med_backend.clinical_data.routes import PatientScopeHeader, enforce_patient_scope
from mage_med_backend.embeddings.service import EmbeddingNotFound, EmbeddingService

Result = TypeVar("Result")


def _call(operation: Callable[[], Result]) -> Result:
    try:
        return operation()
    except EmbeddingNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (EmbeddingInputError, ClinicalTextError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except IndexIncompatible as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (EmbeddingUnavailable, IndexUnavailable) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def create_embeddings_router(service: EmbeddingService) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["embeddings"])

    @router.get("/embeddings/status", response_model=EmbeddingModelStatus)
    def model_status() -> EmbeddingModelStatus:
        return service.provider.status()

    @router.post("/patients/{patient_id}/embeddings/indexes", response_model=EmbeddingIndexReport)
    def index_patient(
        patient_id: UUID, patient_scope: PatientScopeHeader = None, rebuild: bool = False
    ) -> EmbeddingIndexReport:
        enforce_patient_scope(patient_id, patient_scope)
        return _call(
            lambda: service.build(
                EmbeddingScope(kind="patient", patient_id=patient_id), rebuild=rebuild
            )
        )

    @router.get(
        "/patients/{patient_id}/embeddings/indexes/{index_id}",
        response_model=EmbeddingIndexManifest,
    )
    def patient_index(
        patient_id: UUID, index_id: UUID, patient_scope: PatientScopeHeader = None
    ) -> EmbeddingIndexManifest:
        enforce_patient_scope(patient_id, patient_scope)
        return _call(
            lambda: service.get_index(
                EmbeddingScope(kind="patient", patient_id=patient_id), index_id
            )
        )

    @router.post("/patients/{patient_id}/embeddings/search", response_model=EmbeddingSearchResponse)
    def search_patient(
        patient_id: UUID, request: EmbeddingSearchRequest, patient_scope: PatientScopeHeader = None
    ) -> EmbeddingSearchResponse:
        enforce_patient_scope(patient_id, patient_scope)
        return _call(
            lambda: service.search(EmbeddingScope(kind="patient", patient_id=patient_id), request)
        )

    @router.post("/embeddings/reference/documents", response_model=ReferenceDocumentsResponse)
    def reference_documents(request: ReferenceDocumentsRequest) -> ReferenceDocumentsResponse:
        return _call(lambda: service.import_documents(request))

    @router.post("/embeddings/reference/indexes", response_model=EmbeddingIndexReport)
    def index_reference(scope: EmbeddingScope, rebuild: bool = False) -> EmbeddingIndexReport:
        if scope.kind != "reference":
            raise HTTPException(status_code=422, detail="reference endpoint requires corpus scope")
        return _call(lambda: service.build(scope, rebuild=rebuild))

    @router.get(
        "/embeddings/reference/{corpus_id}/{corpus_version}/indexes/{index_id}",
        response_model=EmbeddingIndexManifest,
    )
    def reference_index(
        corpus_id: str, corpus_version: str, index_id: UUID
    ) -> EmbeddingIndexManifest:
        # Scope values have the same validation as request bodies, including safe corpus IDs.
        try:
            scope = EmbeddingScope(
                kind="reference", corpus_id=corpus_id, corpus_version=corpus_version
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="invalid corpus scope") from exc
        return _call(lambda: service.get_index(scope, index_id))

    @router.post(
        "/embeddings/reference/{corpus_id}/{corpus_version}/search",
        response_model=EmbeddingSearchResponse,
    )
    def search_reference(
        corpus_id: str, corpus_version: str, request: EmbeddingSearchRequest
    ) -> EmbeddingSearchResponse:
        try:
            scope = EmbeddingScope(
                kind="reference", corpus_id=corpus_id, corpus_version=corpus_version
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="invalid corpus scope") from exc
        return _call(lambda: service.search(scope, request))

    return router
