"""Run the real MCP workflow and export schemas/trace metadata without clinical text."""

from datetime import datetime
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4

from mage_med_contracts.harness import CreateWorkflowRequest, ExecutionPolicy, ExecutionStatus

from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_backend.verification.service import VerificationService


async def inspect_mcp(settings: Settings, patient_id: UUID, as_of: datetime) -> dict[str, Any]:
    started = perf_counter()
    engine = create_sqlite_engine(settings.database_url)
    sources = RetrievalStore(engine, max_records=settings.retrieval_max_records)
    service = HarnessService(
        engine,
        sources,
        VerificationService(sources),
        policy=ExecutionPolicy(
            max_steps=settings.harness_max_steps,
            max_tool_calls=settings.harness_max_tool_calls,
            max_tokens=settings.harness_max_tokens,
            timeout_seconds=settings.harness_timeout_seconds,
            step_timeout_seconds=settings.harness_step_timeout_seconds,
            retry_limit=settings.harness_retry_limit,
        ),
        mcp_endpoint=settings.mcp_endpoint,
        mcp_signing_key=settings.mcp_signing_key,
        mcp_timeout_seconds=settings.mcp_timeout_seconds,
    )
    try:
        pending = service.create(
            patient_id,
            CreateWorkflowRequest(
                workflow_name="mcp_source_review", idempotency_key=uuid4(), as_of=as_of
            ),
            actor_id=settings.harness_actor_id,
        )
        state = await service.harness.execute(patient_id, pending.context.workflow_id)
        traces = service.store.traces(patient_id, state.context.workflow_id)
        return {
            "schema_version": "1.0.0",
            "status": "run" if state.status == ExecutionStatus.AWAITING_REVIEW else "failed",
            "workflow_id": str(state.context.workflow_id),
            "workflow_state": state.status.value,
            "synthetic": state.context.synthetic,
            "error_code": state.error_code,
            "transport": "mcp_streamable_http",
            "sdk": "mcp==2.3.0",
            "protocol_version": service.mcp_client.last_protocol_version,
            "tools": service.mcp_client.last_discovery,
            "steps_used": state.steps_used,
            "tool_calls": state.tool_calls,
            "elapsed_ms": (perf_counter() - started) * 1000,
            "trace": [event.model_dump(mode="json") for event in traces],
            "human_review_required": True,
        }
    finally:
        await service.harness.close()
        engine.dispose()
