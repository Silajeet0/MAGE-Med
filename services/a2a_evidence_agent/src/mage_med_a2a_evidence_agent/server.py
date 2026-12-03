"""Official A2A SDK routes/executor; no clinical database or model client."""

import asyncio
import hashlib
import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from a2a.auth.user import User
from a2a.helpers.proto_helpers import new_task
from a2a.plugins.manager import PluginManager
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.context import ServerCallContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.routes.common import ServerCallContextBuilder
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types.a2a_pb2 import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    SecurityRequirement,
    SecurityScheme,
    StringList,
    TaskState,
)
from a2a.utils.constants import PROTOCOL_VERSION_CURRENT, TransportProtocol
from google.protobuf.json_format import MessageToDict
from mage_med_agent_harness.a2a_protocol import (
    MEDIA_TYPE,
    NAME,
    SKILL,
    DelegationSigner,
    digest,
    endpoint,
    pack,
    payload,
)
from mage_med_agent_harness.agents import medical_evidence
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.a2a import EVIDENCE_TOOLS, DelegationGrant, EvidenceDelegation
from mage_med_contracts.agents import AgentName, MedicalEvidenceResult
from mage_med_contracts.harness import AgentResult, StepArtifact, ToolName
from mage_med_contracts.reference_evidence import CorpusScope
from pydantic import SecretStr, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def agent_card(origin: str) -> AgentCard:
    return AgentCard(
        name=NAME,
        version="4.0.0",
        description="Read-only Medical Evidence with separate bounded patient and public "
        "reference modes. Pending human review.",
        supported_interfaces=[
            AgentInterface(
                url=endpoint(origin) + "/a2a",
                protocol_binding=TransportProtocol.JSONRPC,
                protocol_version=PROTOCOL_VERSION_CURRENT,
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=[MEDIA_TYPE],
        default_output_modes=[MEDIA_TYPE],
        skills=[
            AgentSkill(
                id=SKILL,
                name="Bounded medical evidence",
                tags=["read-only", "patient-evidence", "external-reference", "review-required"],
                description="Two-stage task using harness-authorized MCP context; reference mode "
                "requests only the approved evidence-search tool.",
                input_modes=[MEDIA_TYPE],
                output_modes=[MEDIA_TYPE],
            )
        ],
        security_schemes={
            "workflow": SecurityScheme(
                http_auth_security_scheme=HTTPAuthSecurityScheme(
                    scheme="bearer", bearer_format="MAGE-Med signed workflow capability"
                )
            )
        },
        security_requirements=[SecurityRequirement(schemes={"workflow": StringList()})],
    )


class CapabilityUser(User):
    def __init__(self, grant: DelegationGrant) -> None:
        self.owner = hashlib.sha256(
            f"{grant.patient_id}:{grant.workflow_id}:{grant.agent_task_id}:{grant.trace_id}".encode()
        ).hexdigest()

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def user_name(self) -> str:
        return self.owner


class ContextBuilder(ServerCallContextBuilder):
    def build(self, request: Request) -> ServerCallContext:
        grant = request.scope["mage_med_grant"]
        return ServerCallContext(
            user=CapabilityUser(grant), state={"grant": grant, "headers": dict(request.headers)}
        )


class Boundary:
    """Authorization/body/operation bounds around, never in place of, SDK dispatch."""

    def __init__(self, app: ASGIApp, signer: DelegationSigner) -> None:
        self.app, self.signer = app, signer

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or (
            scope.get("path") == "/.well-known/agent-card.json" and scope.get("method") == "GET"
        ):
            await self.app(scope, receive, send)
            return
        try:
            if scope.get("path") != "/a2a" or scope.get("method") != "POST":
                await JSONResponse({"error": "not_found"}, status_code=404)(scope, receive, send)
                return
            authorization = Request(scope).headers.get("authorization", "")
            if not authorization.startswith("Bearer "):
                raise HarnessError("a2a_scope_denied")
            grant = self.signer.verify(authorization[7:])
            raw = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                raw.extend(message.get("body", b""))
                if len(raw) > 1024 * 1024:
                    raise HarnessError("a2a_invalid_payload")
                if not message.get("more_body", False):
                    break
            body = json.loads(raw)
            if not isinstance(body, dict) or body.get("method") not in {
                "SendMessage",
                "GetTask",
                "CancelTask",
            }:
                raise HarnessError("a2a_scope_denied")
            scope["mage_med_grant"] = grant
        except (HarnessError, ValueError, UnicodeError) as exc:
            code = exc.code if isinstance(exc, HarnessError) else "a2a_invalid_payload"
            await JSONResponse(
                {"error": code}, status_code=503 if code == "a2a_unavailable" else 403
            )(scope, receive, send)
            return

        consumed = False

        async def replay() -> Message:
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": bytes(raw), "more_body": False}
            return await receive()

        start: Message | None = None
        chunks = bytearray()

        async def safe_send(message: Message) -> None:
            nonlocal start
            if message["type"] == "http.response.start":
                start = message
            elif message["type"] == "http.response.body":
                chunks.extend(message.get("body", b""))
                if message.get("more_body", False):
                    return
                assert start is not None
                response = json.loads(chunks)
                if "error" in response:
                    response["error"] = {
                        "code": response["error"].get("code", -32603),
                        "message": "a2a_invalid_payload",
                    }
                    chunks[:] = json.dumps(response).encode()
                start["headers"] = [
                    (k, v) for k, v in start.get("headers", []) if k.lower() != b"content-length"
                ]
                start["headers"].append((b"content-length", str(len(chunks)).encode()))
                await send(start)
                await send({"type": "http.response.body", "body": bytes(chunks)})

        await self.app(scope, replay, safe_send)


class SuppliedEvidence:
    """Consume authentic MCP read artifacts supplied by the authorizing harness."""

    def __init__(self, request: EvidenceDelegation) -> None:
        self.patient_id, self.remaining = request.task.patient_id, dict(request.tool_artifacts)

    async def call(self, tool: ToolName, *, patient_id: UUID | None = None) -> StepArtifact:
        if patient_id not in {None, self.patient_id}:
            raise HarnessError("patient_scope_violation")
        if tool.value not in EVIDENCE_TOOLS or tool.value not in self.remaining:
            raise HarnessError("tool_denied")
        return self.remaining.pop(tool.value)


class EvidenceExecutor(AgentExecutor):
    def __init__(self, timeout_seconds: float) -> None:
        self.timeout_seconds = timeout_seconds
        self.accepted: dict[UUID, str] = {}

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.task_id is not None and context.context_id is not None
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        grant: DelegationGrant = context.call_context.state["grant"]
        metadata: dict[str, Any] = {
            "trace_id": str(grant.trace_id),
            "agent_task_id": str(grant.agent_task_id),
            "worker_pid": str(os.getpid()),
        }
        initial_sent = False
        try:
            if context.message is None:
                raise HarnessError("a2a_invalid_payload")
            raw = payload(context.message.parts)
            request = EvidenceDelegation.model_validate_json(raw)
            task = request.task
            if (
                digest(raw) != grant.payload_sha256
                or (task.task_id, task.patient_id, task.workflow_id, task.trace_id)
                != (grant.agent_task_id, grant.patient_id, grant.workflow_id, grant.trace_id)
                or context.context_id != str(task.workflow_id)
                or context.metadata.get("trace_id") != str(task.trace_id)
                or (
                    task.deadline_at is not None
                    and grant.expires_at > int(task.deadline_at.timestamp())
                )
            ):
                raise HarnessError("a2a_scope_denied")
            task_sha = (
                digest(task.model_dump_json() + request.reference_request.model_dump_json())
                if request.reference_request
                else digest(task.model_dump_json())
            )
            metadata["task_sha256"] = task_sha
            if request.phase == "prepare":
                if task.task_id in self.accepted or len(self.accepted) >= 128:
                    raise HarnessError("a2a_capacity_exceeded")
                self.accepted[task.task_id] = context.task_id
                initial = new_task(
                    context.task_id, context.context_id, TaskState.TASK_STATE_SUBMITTED
                )
                initial.metadata.update(metadata)
                await event_queue.enqueue_event(initial)
                initial_sent = True
                await updater.start_work()
                await updater.update_status(
                    TaskState.TASK_STATE_INPUT_REQUIRED,
                    metadata={
                        **metadata,
                        "required_tools": [EVIDENCE_TOOLS[1]]
                        if request.mode == "reference"
                        else list(EVIDENCE_TOOLS),
                    },
                )
                return
            current = context.current_task
            if (
                current is None
                or current.status.state != TaskState.TASK_STATE_INPUT_REQUIRED
                or MessageToDict(current.metadata).get("task_sha256") != task_sha
                or self.accepted.get(task.task_id) != context.task_id
            ):
                raise HarnessError("a2a_scope_denied")
            await updater.start_work()
            async with asyncio.timeout(self.timeout_seconds):
                if request.mode == "reference":
                    response = request.tool_artifacts[EVIDENCE_TOOLS[1]].reference_retrieval
                    assert response is not None and task.as_of is not None
                    output = MedicalEvidenceResult(
                        task_id=task.task_id,
                        workflow_id=task.workflow_id,
                        patient_id=task.patient_id,
                        trace_id=task.trace_id,
                        as_of=task.as_of,
                        query=task.agent_input.query,
                        status="completed",
                        evidence_ids=[],
                        claim_ids=[],
                        corpus="external_reference",
                        reference_scope=CorpusScope(
                            corpus_id=response.corpus_id, corpus_version=response.corpus_version
                        ),
                        reference_evidence_ids=[r.evidence_id for r in response.results],
                        missing_information=response.missing,
                        limitations=[
                            "Reference-only context; no patient findings delegated.",
                            "Source correspondence is not clinical entailment or applicability.",
                        ],
                    )
                    result = AgentResult(
                        task_id=task.task_id,
                        workflow_id=task.workflow_id,
                        patient_id=task.patient_id,
                        agent=AgentName.MEDICAL_EVIDENCE,
                        agent_output=output,
                        reference_retrieval=response,
                    )
                else:
                    result = await medical_evidence(task, SuppliedEvidence(request))
            await updater.add_artifact(
                [pack(result)],
                name="medical-reference-v1"
                if request.mode == "reference"
                else "medical-evidence-v2",
                metadata=metadata,
            )
            await updater.update_status(TaskState.TASK_STATE_COMPLETED, metadata=metadata)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            code = (
                "a2a_timeout"
                if isinstance(exc, TimeoutError)
                else exc.code
                if isinstance(exc, HarnessError)
                else "a2a_invalid_payload"
                if isinstance(exc, (ValidationError, ValueError))
                else "a2a_task_failed"
            )
            if context.current_task is None and not initial_sent:
                failed = new_task(context.task_id, context.context_id, TaskState.TASK_STATE_FAILED)
                failed.metadata.update({**metadata, "error_code": code})
                await event_queue.enqueue_event(failed)
            else:
                await updater.update_status(
                    TaskState.TASK_STATE_FAILED, metadata={**metadata, "error_code": code}
                )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.task_id is not None and context.context_id is not None
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


def create_service(
    origin: str,
    key: SecretStr | None,
    *,
    timeout_seconds: float = 60,
    executor: AgentExecutor | None = None,
) -> Starlette:
    # SDK diagnostics can include client-controlled protocol IDs/errors. Only our
    # main harness's content-free ledger is an observation/export boundary.
    sdk_log = logging.getLogger("a2a")
    sdk_log.handlers = [logging.NullHandler()]
    sdk_log.propagate = False
    card = agent_card(origin)
    executor = executor or EvidenceExecutor(timeout_seconds)
    handler = DefaultRequestHandler(
        executor, InMemoryTaskStore(), card, validate_input_modes=True, plugins=PluginManager()
    )

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        yield
        await handler.aclose()

    app = Starlette(
        routes=[
            *create_agent_card_routes(card),
            *create_jsonrpc_routes(handler, "/a2a", context_builder=ContextBuilder()),
        ],
        lifespan=lifespan,
    )
    app.state.executor, app.state.handler = executor, handler
    app.add_middleware(Boundary, signer=DelegationSigner(key))
    return app
