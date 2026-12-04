"""FastAPI composition root for the MAGE-Med backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mage_med_contracts import ErrorResponse, HealthResponse, HealthStatus
from mage_med_contracts.harness import ExecutionPolicy
from mage_med_generation.provider import LLMProvider
from mage_med_knowledge_graph import Neo4jConnectivity, Neo4jGraphRepository, create_neo4j_driver
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from mage_med_mcp.server import ClinicalMcpServer
from mage_med_retrieval.embedding import EmbeddingProvider

from mage_med_backend import __version__
from mage_med_backend.api_catalog import catalog_router
from mage_med_backend.auth import AuthService, api_authorize, auth_router
from mage_med_backend.clinical_data import ClinicalDataService
from mage_med_backend.clinical_data.routes import create_clinical_data_router
from mage_med_backend.config import Settings, get_settings
from mage_med_backend.database import SqliteConnectivity, create_sqlite_engine
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.routes import create_embeddings_router
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.errors import register_error_handlers
from mage_med_backend.generation import create_llm_provider
from mage_med_backend.generation.routes import create_generation_router
from mage_med_backend.generation.service import SynthesisService
from mage_med_backend.harness.mcp_reads import ApplicationMcpReads
from mage_med_backend.harness.routes import create_harness_router
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.health import Connectivity, HealthService
from mage_med_backend.importing import FhirImportService
from mage_med_backend.importing.routes import create_import_router
from mage_med_backend.importing.text_routes import create_text_router
from mage_med_backend.importing.text_service import ClinicalTextService
from mage_med_backend.logging import configure_logging
from mage_med_backend.middleware import RequestIdMiddleware
from mage_med_backend.reference.retrieval import ReferenceRetrievalService
from mage_med_backend.reference.routes import reference_router
from mage_med_backend.reference.service import ReferenceCorpusService
from mage_med_backend.retrieval.routes import create_retrieval_router
from mage_med_backend.retrieval.service import RetrievalService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_backend.verification.routes import create_verification_router
from mage_med_backend.verification.service import VerificationService

SERVICE_NAME = "mage-med-backend"


def create_app(
    settings: Settings | None = None,
    *,
    neo4j_connectivity: Connectivity | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    retrieval_graph: Neo4jGraphRepository | None = None,
    llm_provider: LLMProvider | None = None,
) -> FastAPI:
    """Create the API with explicit settings and injectable connectivity boundaries."""

    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)
    engine = create_sqlite_engine(resolved_settings.database_url)
    sqlite_connectivity = SqliteConnectivity(engine)
    graph_connectivity = neo4j_connectivity or Neo4jConnectivity(
        uri=resolved_settings.neo4j_uri,
        username=resolved_settings.neo4j_username,
        password=resolved_settings.neo4j_password,
        database=resolved_settings.neo4j_database,
        timeout_seconds=resolved_settings.neo4j_timeout_seconds,
    )
    health_service = HealthService(sqlite_connectivity, graph_connectivity)
    retrieval_driver = (
        create_neo4j_driver(
            uri=resolved_settings.neo4j_uri,
            username=resolved_settings.neo4j_username,
            password=resolved_settings.neo4j_password,
            timeout_seconds=resolved_settings.neo4j_timeout_seconds,
        )
        if retrieval_graph is None
        else None
    )
    graph_repository: Neo4jGraphRepository
    if retrieval_graph is None:
        assert retrieval_driver is not None
        graph_repository = ReferenceGraphRepository(
            retrieval_driver, database=resolved_settings.neo4j_database
        )
    else:
        graph_repository = retrieval_graph

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with app.state.mcp_server.server.session_manager.run():
            try:
                await app.state.operations_service.start()
                yield
            finally:
                await app.state.harness_service.harness.close()
                await app.state.operations_service.close()
        health_service.close()
        if retrieval_driver is not None:
            retrieval_driver.close()

    app = FastAPI(
        title="MAGE-Med API",
        description="Research-grade clinician-supervised proof-of-concept API",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.api_max_body_bytes = resolved_settings.api_max_body_bytes
    app.state.auth_service = AuthService(engine, resolved_settings.auth_token_ttl_seconds)
    app.include_router(auth_router(app.state.auth_service))
    app.state.health_service = health_service
    app.state.fhir_import_service = FhirImportService(
        engine,
        max_bytes=resolved_settings.fhir_max_upload_bytes,
        text_import_root=resolved_settings.clinical_text_import_root,
        max_note_bytes=resolved_settings.clinical_text_max_note_bytes,
        chunk_characters=resolved_settings.clinical_text_chunk_characters,
        chunk_overlap=resolved_settings.clinical_text_chunk_overlap,
    )
    app.state.clinical_text_service = ClinicalTextService(
        engine,
        max_upload_bytes=resolved_settings.clinical_text_max_upload_bytes,
        max_note_bytes=resolved_settings.clinical_text_max_note_bytes,
        max_notes=resolved_settings.clinical_text_max_notes,
        chunk_characters=resolved_settings.clinical_text_chunk_characters,
        chunk_overlap=resolved_settings.clinical_text_chunk_overlap,
    )
    app.state.clinical_data_service = ClinicalDataService(engine)
    app.state.embedding_service = EmbeddingService(
        engine,
        embedding_provider or create_embedding_provider(resolved_settings),
        resolved_settings.embedding_index_root,
        max_sources=resolved_settings.embedding_max_sources,
    )
    app.state.retrieval_service = RetrievalService(
        RetrievalStore(engine, max_records=resolved_settings.retrieval_max_records),
        app.state.embedding_service,
        graph_repository,
        graph_timeout_seconds=resolved_settings.retrieval_graph_timeout_seconds,
    )
    app.state.reference_retrieval_service = ReferenceRetrievalService(
        ReferenceCorpusService(engine, app.state.embedding_service),
        graph_repository if isinstance(graph_repository, ReferenceGraphRepository) else None,
        allowed_corpora=frozenset(resolved_settings.reference_allowed_corpora),
    )
    app.add_middleware(RequestIdMiddleware)
    app.state.synthesis_service = SynthesisService(
        app.state.retrieval_service,
        llm_provider or create_llm_provider(resolved_settings),
        max_evidence=resolved_settings.llm_max_evidence,
    )
    app.state.verification_service = VerificationService(app.state.retrieval_service.store)
    app.state.clinical_synthesis_service = SynthesisService(
        app.state.retrieval_service,
        app.state.synthesis_service.provider,
        max_evidence=resolved_settings.clinical_synthesis_max_evidence,
    )
    app.state.harness_service = HarnessService(
        engine,
        app.state.retrieval_service.store,
        app.state.verification_service,
        reference_retrieval=app.state.reference_retrieval_service,
        policy=ExecutionPolicy(
            max_steps=resolved_settings.harness_max_steps,
            max_tool_calls=resolved_settings.harness_max_tool_calls,
            max_tokens=resolved_settings.harness_max_tokens,
            timeout_seconds=resolved_settings.harness_timeout_seconds,
            step_timeout_seconds=resolved_settings.harness_step_timeout_seconds,
            retry_limit=resolved_settings.harness_retry_limit,
        ),
        mcp_endpoint=resolved_settings.mcp_endpoint,
        mcp_signing_key=resolved_settings.mcp_signing_key,
        mcp_timeout_seconds=resolved_settings.mcp_timeout_seconds,
        a2a_endpoint=resolved_settings.a2a_endpoint,
        a2a_signing_key=resolved_settings.a2a_signing_key,
        a2a_timeout_seconds=resolved_settings.a2a_timeout_seconds,
        synthesis=app.state.clinical_synthesis_service,
        clinical_policy=ExecutionPolicy(
            max_steps=resolved_settings.clinical_workflow_max_steps,
            max_tool_calls=resolved_settings.clinical_workflow_max_tool_calls,
            max_tokens=resolved_settings.clinical_workflow_max_tokens,
            timeout_seconds=resolved_settings.clinical_workflow_timeout_seconds,
            step_timeout_seconds=resolved_settings.clinical_workflow_step_timeout_seconds,
            retry_limit=0,
        ),
    )
    from mage_med_backend.operations.routes import operations_router
    from mage_med_backend.operations.service import OperationsService

    app.state.operations_service = OperationsService(app.state.harness_service, resolved_settings)
    app.state.harness_service.store.tracking_checkpoint = app.state.operations_service.checkpoint
    app.include_router(
        operations_router(app.state.operations_service), dependencies=[Depends(api_authorize)]
    )
    from mage_med_backend.graph_explorer import GraphExplorerService, explorer_router

    app.state.graph_explorer_service = GraphExplorerService(
        app.state.harness_service, app.state.reference_retrieval_service
    )
    app.include_router(
        explorer_router(app.state.graph_explorer_service), dependencies=[Depends(api_authorize)]
    )
    app.state.mcp_server = ClinicalMcpServer(
        app.state.harness_service.mcp_signer,
        ApplicationMcpReads(
            app.state.harness_service, app.state.clinical_data_service, app.state.retrieval_service
        ),
        timeout_seconds=resolved_settings.mcp_timeout_seconds,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Patient-Scope", "X-Request-ID", "Authorization"],
        expose_headers=["X-Request-ID", "X-Execution-Request-ID"],
    )
    register_error_handlers(app)
    api = APIRouter(
        dependencies=[Depends(api_authorize)],
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    api.include_router(
        create_import_router(
            app.state.fhir_import_service,
            max_bytes=resolved_settings.fhir_max_upload_bytes,
        )
    )
    api.include_router(
        create_text_router(
            app.state.clinical_text_service,
            max_bytes=resolved_settings.clinical_text_max_upload_bytes,
        )
    )
    api.include_router(create_clinical_data_router(app.state.clinical_data_service))
    api.include_router(create_embeddings_router(app.state.embedding_service))
    api.include_router(create_retrieval_router(app.state.retrieval_service))
    api.include_router(reference_router(app.state.reference_retrieval_service))
    api.include_router(create_generation_router(app.state.synthesis_service))
    api.include_router(create_verification_router(app.state.verification_service))
    api.include_router(create_harness_router(app.state.harness_service, resolved_settings))

    api.include_router(catalog_router(app.state.retrieval_service, app.state.harness_service))
    api.include_router(
        create_harness_router(app.state.harness_service, resolved_settings, collection="runs")
    )
    app.include_router(api)

    @app.get(
        "/api/v1/health/live",
        response_model=HealthResponse,
        responses={500: {"model": ErrorResponse}},
        tags=["health"],
    )
    async def liveness(request: Request) -> HealthResponse:
        return HealthResponse(
            service=SERVICE_NAME,
            version=__version__,
            status=HealthStatus.HEALTHY,
            request_id=cast(str, request.state.request_id),
        )

    @app.get(
        "/api/v1/operations/health",
        response_model=HealthResponse,
        dependencies=[Depends(api_authorize)],
    )
    @app.get(
        "/api/v1/health/ready",
        response_model=HealthResponse,
        responses={503: {"model": HealthResponse}, 500: {"model": ErrorResponse}},
        tags=["health"],
    )
    async def readiness(request: Request, response: Response) -> HealthResponse | JSONResponse:
        request_id = cast(str, request.state.request_id)
        result = health_service.readiness(request_id)
        body = HealthResponse(
            service=SERVICE_NAME,
            version=__version__,
            status=result.status,
            request_id=request_id,
            components=result.components,
        )
        if result.status is HealthStatus.NOT_READY:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=body.model_dump(mode="json"),
            )
        response.status_code = status.HTTP_200_OK
        return body

    app.mount("/", app.state.mcp_server.app)
    return app


app = create_app()
