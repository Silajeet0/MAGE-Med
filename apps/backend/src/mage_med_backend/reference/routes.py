"""Authenticated reference retrieval; legacy clinical evidence routes are unchanged."""

from fastapi import APIRouter, HTTPException
from mage_med_contracts.reference_evidence import (
    ReferenceRetrievalRequest,
    ReferenceRetrievalResponse,
)
from mage_med_ingestion.reference_corpus import CorpusError

from mage_med_backend.reference.retrieval import ReferenceAccessDenied, ReferenceRetrievalService


def reference_router(service: ReferenceRetrievalService) -> APIRouter:
    router = APIRouter(prefix="/api/v1/reference-evidence", tags=["reference evidence"])

    @router.post("/search", response_model=ReferenceRetrievalResponse)
    def search(request: ReferenceRetrievalRequest) -> ReferenceRetrievalResponse:
        try:
            return service.retrieve(request)
        except ReferenceAccessDenied:
            raise HTTPException(403, "reference_corpus_access_denied") from None
        except CorpusError:
            raise HTTPException(409, "reference_sources_inconsistent") from None
        except ValueError:
            raise HTTPException(422, "reference_query_invalid") from None

    return router
