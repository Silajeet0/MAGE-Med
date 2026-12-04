"""One official SDK Streamable HTTP server; no custom JSON-RPC transport."""

import asyncio
import json
from time import perf_counter
from typing import Any, Protocol
from uuid import UUID

from mage_med_contracts.mcp import (
    INPUT_MODELS,
    McpGrant,
    McpToolName,
    McpToolOutput,
    PatientToolInput,
)
from mcp.server import Server, ServerRequestContext
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
    ToolAnnotations,
)
from pydantic import ValidationError
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from mage_med_mcp.security import CapabilitySigner, McpBoundaryError


class ClinicalReadPort(Protocol):
    def authorize(
        self, grant: McpGrant, tool: McpToolName | None, patient_id: UUID | None = None
    ) -> None: ...
    async def execute(
        self, grant: McpGrant, tool: McpToolName, arguments: PatientToolInput
    ) -> McpToolOutput: ...
    def trace(
        self,
        grant: McpGrant,
        tool: McpToolName | None,
        *,
        protocol: str,
        error_code: str | None = None,
        elapsed_ms: float | None = None,
        mcp_call_id: UUID | None = None,
        retrieval_elapsed_ms: float | None = None,
        retrieval_index_id: UUID | None = None,
        retrieval_mode: str | None = None,
    ) -> None: ...


class CapabilityMiddleware:
    """Local out-of-band credentials protect the SDK endpoint before protocol parsing."""

    def __init__(self, app: ASGIApp, signer: CapabilitySigner, reads: ClinicalReadPort) -> None:
        self.app, self.signer, self.reads = app, signer, reads

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope.get("path") != "/mcp":
            raise HTTPException(404, "Not Found")
        try:
            header = Request(scope).headers.get("authorization", "")
            if not header.startswith("Bearer "):
                raise McpBoundaryError("mcp_auth_required")
            grant = self.signer.verify(header[7:])
            self.reads.authorize(grant, None)
        except McpBoundaryError as exc:
            status = (
                503
                if exc.code == "mcp_unavailable"
                else 401
                if exc.code == "mcp_auth_required"
                else 403
            )
            await JSONResponse(
                {"error": exc.code},
                status_code=status,
                headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
            )(scope, receive, send)
            return
        await self.app(scope, receive, send)


class ClinicalMcpServer:
    def __init__(
        self, signer: CapabilitySigner, reads: ClinicalReadPort, *, timeout_seconds: float
    ) -> None:
        self.signer, self.reads = signer, reads
        self.timeout_seconds = timeout_seconds
        self.tools = [
            Tool(
                name=name.value,
                description=f"Read-only {name.value.replace('_', ' ')}. Requires review.",
                input_schema=INPUT_MODELS[name].model_json_schema(),
                output_schema=McpToolOutput.model_json_schema(),
                annotations=ToolAnnotations(
                    read_only_hint=True,
                    destructive_hint=False,
                    idempotent_hint=True,
                    open_world_hint=False,
                ),
            )
            for name in McpToolName
        ]
        self.server: Server[dict[str, Any]] = Server(
            "mage-med-clinical-context",
            version="1.0.0",
            on_list_tools=self.list_tools,
            on_call_tool=self.call_tool,
        )
        # SDK-supported opt-out: our content-free ledger owns tracing. No SDK
        # spans should export client-controlled IDs, methods or error strings.
        self.server.middleware.clear()
        self.transport_app = self.server.streamable_http_app(
            stateless_http=True,
            json_response=True,
            max_request_body_size=64 * 1024,
        )
        self.app = CapabilityMiddleware(self.transport_app, signer, reads)

    def _grant(self, ctx: ServerRequestContext[dict[str, Any], Request]) -> McpGrant:
        if ctx.request is None:
            raise McpBoundaryError("mcp_auth_required")
        header = ctx.request.headers.get("authorization", "")
        if not header.startswith("Bearer "):
            raise McpBoundaryError("mcp_auth_required")
        grant = self.signer.verify(header[7:])
        return grant

    async def list_tools(
        self,
        ctx: ServerRequestContext[dict[str, Any], Request],
        params: PaginatedRequestParams | None,
    ) -> ListToolsResult:
        self.reads.authorize(self._grant(ctx), None)
        return ListToolsResult(tools=self.tools)

    async def call_tool(
        self, ctx: ServerRequestContext[dict[str, Any], Request], params: CallToolRequestParams
    ) -> CallToolResult:
        started, grant, tool = perf_counter(), None, None
        call_id = None
        try:
            grant = self._grant(ctx)
            if (ctx.meta or {}).get("mage_med_trace_id") != str(grant.trace_id):
                raise McpBoundaryError("mcp_scope_denied")
            raw_call_id = (ctx.meta or {}).get("mage_med_call_id")
            if raw_call_id is not None:
                call_id = UUID(str(raw_call_id))
            try:
                tool = McpToolName(params.name)
            except ValueError:
                raise McpBoundaryError("mcp_tool_denied") from None
            self.reads.authorize(grant, tool)
            try:
                arguments = INPUT_MODELS[tool].model_validate(params.arguments or {})
            except (ValidationError, ValueError, UnicodeError):
                raise McpBoundaryError("mcp_invalid_arguments") from None
            self.reads.authorize(grant, tool, arguments.patient_id)
            async with asyncio.timeout(self.timeout_seconds):
                output = await self.reads.execute(grant, tool, arguments)
            self.reads.authorize(grant, tool, output.patient_id)
            body = output.model_dump(mode="json")
            if len(json.dumps(body).encode()) > 512 * 1024:
                raise McpBoundaryError("mcp_invalid_result")
            retrieval = output.retrieval or output.reference_retrieval
            self.reads.trace(
                grant,
                tool,
                protocol=ctx.protocol_version,
                elapsed_ms=(perf_counter() - started) * 1000,
                mcp_call_id=call_id,
                retrieval_elapsed_ms=retrieval.elapsed_ms if retrieval else None,
                retrieval_index_id=retrieval.index_id if retrieval else None,
                retrieval_mode=(
                    output.retrieval.mode
                    if output.retrieval
                    else output.reference_retrieval.request.mode
                    if output.reference_retrieval
                    else None
                ),
            )
            return CallToolResult(
                structured_content=body, content=[TextContent(type="text", text=json.dumps(body))]
            )
        except Exception as exc:
            code = (
                "mcp_timeout"
                if isinstance(exc, TimeoutError)
                else exc.code
                if isinstance(exc, McpBoundaryError)
                else "mcp_source_unavailable"
            )
            if grant is not None:
                self.reads.trace(
                    grant,
                    tool,
                    protocol=ctx.protocol_version,
                    error_code=code,
                    mcp_call_id=call_id,
                    elapsed_ms=(perf_counter() - started) * 1000,
                )
            return CallToolResult(is_error=True, content=[TextContent(type="text", text=code)])
