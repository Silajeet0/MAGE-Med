"""Official MCP SDK client used by approved harness adapters, over actual HTTP."""

import asyncio
import time
from collections.abc import Callable
from typing import Any, cast
from uuid import uuid4

from httpx2 import AsyncClient, TimeoutException
from mage_med_contracts.harness import ExecutionStatus, ToolName, WorkflowContext
from mage_med_contracts.mcp import (
    INPUT_MODELS,
    McpGrant,
    McpToolName,
    McpToolOutput,
    PatientToolInput,
)
from mage_med_contracts.reference_evidence import CorpusScope
from mage_med_mcp.security import CapabilitySigner, McpBoundaryError, local_endpoint
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import RequestParamsMeta
from pydantic import ValidationError

from mage_med_agent_harness.ports import WorkflowStore
from mage_med_agent_harness.registry import Registry


def _transport_timeout(error: BaseException, seen: set[int] | None = None) -> bool:
    """SDK task-group cleanup may wrap HTTP timeouts; inspect types, never messages."""
    visited = set() if seen is None else seen
    if id(error) in visited:
        return False
    visited.add(id(error))
    if isinstance(error, (TimeoutError, TimeoutException)):
        return True
    if isinstance(error, BaseExceptionGroup) and any(
        _transport_timeout(item, visited) for item in error.exceptions
    ):
        return True
    return any(
        _transport_timeout(item, visited)
        for item in (error.__cause__, error.__context__)
        if item is not None
    )


def _boundary_error(error: BaseException, seen: set[int] | None = None) -> McpBoundaryError | None:
    """Preserve an allowlisted tool failure wrapped by SDK task-group cleanup."""
    visited = set() if seen is None else seen
    if id(error) in visited:
        return None
    visited.add(id(error))
    if isinstance(error, McpBoundaryError):
        return error
    nested = list(error.exceptions) if isinstance(error, BaseExceptionGroup) else []
    nested.extend(item for item in (error.__cause__, error.__context__) if item is not None)
    for item in nested:
        found = _boundary_error(item, visited)
        if found is not None:
            return found
    return None


class HarnessMcpClient:
    def __init__(
        self,
        registry: Registry,
        store: WorkflowStore,
        signer: CapabilitySigner,
        endpoint: str,
        *,
        timeout_seconds: float,
        trace: Callable[[WorkflowContext, str, dict[str, Any]], None],
    ) -> None:
        self.registry, self.store, self.signer = registry, store, signer
        self.endpoint, self.timeout_seconds, self.trace = (
            local_endpoint(endpoint),
            timeout_seconds,
            trace,
        )
        self.last_discovery: list[dict[str, Any]] = []
        self.last_protocol_version: str | None = None

    def grant(self, context: WorkflowContext, tool: McpToolName) -> McpGrant:
        state = self.store.get(context.patient_id, context.workflow_id)
        definition = self.registry.definition(state.workflow_name, state.workflow_version)
        if (
            state.context != context
            or state.status != ExecutionStatus.RUNNING
            or state.deadline_at is None
        ):
            raise McpBoundaryError("mcp_execution_inactive")
        if state.next_step >= len(definition.steps):
            raise McpBoundaryError("mcp_execution_inactive")
        owner = definition.steps[state.next_step].agent
        if not any(
            p.tool == ToolName(tool.value) and p.agent == owner and p.purpose == context.purpose
            for p in definition.permissions
        ):
            raise McpBoundaryError("mcp_tool_denied")
        return McpGrant(
            corpus_scope=CorpusScope(
                corpus_id=context.reference_request.corpus_id,
                corpus_version=context.reference_request.corpus_version,
            )
            if context.reference_request is not None
            and definition.steps[state.next_step].step_id == "reference-evidence"
            else None,
            workflow_id=context.workflow_id,
            patient_id=context.patient_id,
            trace_id=context.trace_id,
            tools=[tool],
            expires_at=int(
                min(time.time() + self.timeout_seconds + 5, state.deadline_at.timestamp())
            ),
        )

    async def invoke(
        self, context: WorkflowContext, tool: McpToolName, arguments: PatientToolInput
    ) -> McpToolOutput:
        deadline: asyncio.Timeout | None = None
        try:
            try:
                arguments = INPUT_MODELS[tool].model_validate(arguments.model_dump())
            except (ValidationError, ValueError, UnicodeError):
                raise McpBoundaryError("mcp_invalid_arguments") from None
            if arguments.patient_id != context.patient_id:
                raise McpBoundaryError("mcp_scope_denied")
            grant = self.grant(context, tool)  # Deny before touching the network.
            reference = getattr(arguments, "reference_request", None)
            if reference is not None and (
                grant.corpus_scope is None or reference != context.reference_request
            ):
                raise McpBoundaryError("mcp_scope_denied")
            token = self.signer.sign(grant)
            deadline = asyncio.timeout(self.timeout_seconds)
            async with deadline:
                async with AsyncClient(
                    headers={"Authorization": "Bearer " + token},
                    timeout=self.timeout_seconds,
                    trust_env=False,
                    follow_redirects=False,
                ) as http:
                    transport = streamable_http_client(
                        self.endpoint, http_client=http, max_sse_event_size=1024 * 1024
                    )
                    async with Client(transport) as client:
                        listed = await client.list_tools()
                        if (
                            client.server_info is None
                            or client.server_info.name != "mage-med-clinical-context"
                        ):
                            raise McpBoundaryError("mcp_schema_mismatch")
                        tools = {item.name: item for item in listed.tools}
                        if len(listed.tools) != 5 or set(tools) != {
                            name.value for name in McpToolName
                        }:
                            raise McpBoundaryError("mcp_schema_mismatch")
                        for name in McpToolName:
                            item = tools[name.value]
                            if (
                                item.input_schema != INPUT_MODELS[name].model_json_schema()
                                or item.output_schema != McpToolOutput.model_json_schema()
                                or item.annotations is None
                                or item.annotations.read_only_hint is not True
                            ):
                                raise McpBoundaryError("mcp_schema_mismatch")
                        call_id = uuid4()
                        fields = {
                            "mcp_call_id": call_id,
                            "mcp_tool": tool,
                            "transport": "mcp_streamable_http",
                            "protocol_version": client.protocol_version,
                        }
                        self.last_discovery = [
                            item.model_dump(mode="json", by_alias=True) for item in listed.tools
                        ]
                        self.last_protocol_version = client.protocol_version
                        self.trace(context, "mcp_discovered", fields)
                        result = await client.call_tool(
                            tool.value,
                            arguments.model_dump(mode="json"),
                            # SDK's open TypedDict (PEP 728) permits application metadata;
                            # this mypy version still treats its extra_items as closed.
                            meta=cast(
                                RequestParamsMeta,
                                {
                                    "mage_med_trace_id": str(context.trace_id),
                                    "mage_med_call_id": str(call_id),
                                },
                            ),
                        )
                        if result.is_error:
                            # Accept only fixed codes; no raw server error text enters logs/state.
                            code = next(
                                (getattr(block, "text", "") for block in result.content), ""
                            )
                            raise McpBoundaryError(code)
                        output = McpToolOutput.model_validate(result.structured_content)
                        if (
                            output.tool != tool
                            or output.patient_id != context.patient_id
                            or output.workflow_id != context.workflow_id
                            or output.trace_id != context.trace_id
                            or output.source_snapshot_sha256 != context.source_snapshot_sha256
                            or output.synthetic != context.synthetic
                        ):
                            raise McpBoundaryError("mcp_invalid_result")
                        if output.reference_retrieval is not None and (
                            reference is None or output.reference_retrieval.request != reference
                        ):
                            raise McpBoundaryError("mcp_invalid_result")
                        self.grant(
                            context, tool
                        )  # Cancellation/revocation also wins after the reply.
                        self.trace(context, "mcp_client_call", fields)
                        return output
        except McpBoundaryError:
            raise
        except (ValidationError, ValueError, UnicodeError):
            raise McpBoundaryError("mcp_invalid_result") from None
        except TimeoutError:
            raise McpBoundaryError("mcp_timeout") from None
        except Exception as exc:
            boundary_error = _boundary_error(exc)
            if boundary_error is not None:
                raise McpBoundaryError(boundary_error.code) from None
            code = (
                "mcp_timeout"
                if (deadline is not None and deadline.expired()) or _transport_timeout(exc)
                else "mcp_unavailable"
            )
            raise McpBoundaryError(code) from None
