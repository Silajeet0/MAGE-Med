"""Genuine SDK discovery/task exchange; never a local Medical Evidence fallback."""

import asyncio
import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.helpers.proto_helpers import new_message
from a2a.types.a2a_pb2 import (
    CancelTaskRequest,
    GetTaskRequest,
    Role,
    SendMessageRequest,
    Task,
    TaskState,
)
from a2a.utils.constants import PROTOCOL_VERSION_CURRENT, TransportProtocol
from google.protobuf.json_format import MessageToDict
from httpx2 import AsyncClient
from mage_med_contracts.a2a import EVIDENCE_TOOLS, DelegationGrant, EvidenceDelegation
from mage_med_contracts.agents import AgentInput, AgentName, MedicalEvidenceResult
from mage_med_contracts.harness import AgentResult, AgentTask, StepArtifact, ToolName
from mage_med_contracts.reference_evidence import ReferenceRetrievalRequest
from pydantic import SecretStr, ValidationError

from mage_med_agent_harness.a2a_protocol import (
    MEDIA_TYPE,
    NAME,
    SKILL,
    DelegationSigner,
    digest,
    endpoint,
    exact_result,
    pack,
    private_sdk_logs,
    unpack,
)
from mage_med_agent_harness.mcp_client import _transport_timeout
from mage_med_agent_harness.registry import AgentAccess
from mage_med_agent_harness.state import HarnessError


class HarnessA2AClient:
    def __init__(
        self,
        origin: str,
        key: SecretStr | None,
        *,
        timeout_seconds: float,
        trace: Callable[[AgentTask, str, dict[str, Any]], None],
    ) -> None:
        self.origin, self.signer = endpoint(origin), DelegationSigner(key)
        private_sdk_logs()
        self.timeout_seconds, self.trace = timeout_seconds, trace

    def _event(
        self, task: AgentTask, event: str, remote: Task | None = None, **fields: Any
    ) -> None:
        self.trace(
            task,
            event,
            {
                "agent": AgentName.MEDICAL_EVIDENCE,
                "transport": "a2a_jsonrpc",
                "protocol_version": PROTOCOL_VERSION_CURRENT,
                **(
                    {
                        "a2a_task_id": UUID(remote.id),
                        "a2a_state": TaskState.Name(remote.status.state).removeprefix(
                            "TASK_STATE_"
                        ),
                    }
                    if remote is not None
                    else {}
                ),
                **fields,
            },
        )

    def authorize(self, http: AsyncClient, request: EvidenceDelegation) -> None:
        task = request.task
        expires = min(
            time.time() + self.timeout_seconds + 5,
            task.deadline_at.timestamp() if task.deadline_at is not None else float("inf"),
        )
        if expires <= time.time():
            raise HarnessError("workflow_timeout")
        http.headers["Authorization"] = "Bearer " + self.signer.sign(
            DelegationGrant(
                patient_id=task.patient_id,
                workflow_id=task.workflow_id,
                agent_task_id=task.task_id,
                trace_id=task.trace_id,
                expires_at=int(expires),
                payload_sha256=digest(request.model_dump_json()),
            )
        )

    async def delegate(
        self,
        original: AgentTask,
        access: AgentAccess,
        *,
        reference_request: ReferenceRetrievalRequest | None = None,
    ) -> AgentResult:
        try:
            task = original.model_copy(
                update={
                    "input_evidence_ids": [],
                    "remaining_tokens": 0,
                    "agent_input": AgentInput(
                        query=reference_request.query
                        if reference_request
                        else original.agent_input.query,
                        focus=None if reference_request else original.agent_input.focus,
                    ),
                }
            )
            mode = "reference" if reference_request else "patient"
            wire = {
                "mode": mode,
                "schema_version": "2.0.0" if reference_request else "1.0.0",
                "reference_request": reference_request,
            }
            prepare = EvidenceDelegation.model_validate({"phase": "prepare", "task": task, **wire})
            required_tools = (EVIDENCE_TOOLS[1],) if reference_request else EVIDENCE_TOOLS
            async with asyncio.timeout(self.timeout_seconds):
                async with AsyncClient(
                    timeout=self.timeout_seconds, trust_env=False, follow_redirects=False
                ) as http:
                    self.authorize(
                        http, prepare
                    )  # Missing configuration fails before any network read.
                    card = await A2ACardResolver(http, self.origin).get_agent_card()
                    if (
                        card.name != NAME
                        or card.version not in {"3.0.0", "4.0.0"}
                        or (reference_request is not None and card.version != "4.0.0")
                        or len(card.supported_interfaces) != 1
                        or card.supported_interfaces[0].url != self.origin + "/a2a"
                        or card.supported_interfaces[0].protocol_binding
                        != TransportProtocol.JSONRPC
                        or card.supported_interfaces[0].protocol_version != PROTOCOL_VERSION_CURRENT
                        or [skill.id for skill in card.skills] != [SKILL]
                        or list(card.default_input_modes) != [MEDIA_TYPE]
                        or list(card.default_output_modes) != [MEDIA_TYPE]
                        or "workflow" not in card.security_schemes
                        or card.security_schemes["workflow"].http_auth_security_scheme.scheme
                        != "bearer"
                    ):
                        raise HarnessError("a2a_invalid_card")
                    self._event(task, "a2a_discovered")
                    client = ClientFactory(
                        ClientConfig(
                            streaming=False,
                            polling=True,
                            httpx_client=http,
                            supported_protocol_bindings=[TransportProtocol.JSONRPC],
                            accepted_output_modes=[MEDIA_TYPE],
                        )
                    ).create(card)
                    remote: Task | None = None
                    done = False
                    last_message_id = None
                    try:

                        async def send(
                            request: EvidenceDelegation, task_id: str | None = None
                        ) -> Task:
                            nonlocal last_message_id
                            self.authorize(http, request)
                            message = new_message(
                                [pack(request)],
                                context_id=str(task.workflow_id),
                                task_id=task_id,
                                role=Role.ROLE_USER,
                            )
                            result = None
                            async for response in client.send_message(
                                SendMessageRequest(
                                    message=message,
                                    metadata={"trace_id": str(task.trace_id)},
                                )
                            ):
                                if not response.HasField("task") or result is not None:
                                    raise HarnessError("a2a_invalid_artifact")
                                result = response.task
                            if result is None or result.context_id != str(task.workflow_id):
                                raise HarnessError("a2a_invalid_artifact")
                            last_message_id = UUID(message.message_id)
                            return result

                        async def poll(current: Task, wanted: int) -> Task:
                            last = None
                            for _ in range(256):
                                if current.status.state != last:
                                    self._event(task, "a2a_task_status", current)
                                    last = current.status.state
                                if current.context_id != str(task.workflow_id):
                                    raise HarnessError("a2a_invalid_artifact")
                                if current.status.state == wanted:
                                    if MessageToDict(current.metadata).get("trace_id") != str(
                                        task.trace_id
                                    ):
                                        raise HarnessError("a2a_invalid_artifact")
                                    return current
                                if current.status.state in {
                                    TaskState.TASK_STATE_FAILED,
                                    TaskState.TASK_STATE_REJECTED,
                                    TaskState.TASK_STATE_CANCELED,
                                    TaskState.TASK_STATE_COMPLETED,
                                }:
                                    raise HarnessError(
                                        str(
                                            MessageToDict(current.metadata).get(
                                                "error_code", "a2a_task_failed"
                                            )
                                        )
                                    )
                                await asyncio.sleep(0.03)
                                current = await client.get_task(
                                    GetTaskRequest(id=current.id, history_length=0)
                                )
                            raise HarnessError("a2a_timeout")

                        remote = await send(prepare)
                        self._event(task, "a2a_submitted", remote, a2a_message_id=last_message_id)
                        remote = await poll(remote, TaskState.TASK_STATE_INPUT_REQUIRED)
                        if MessageToDict(remote.metadata).get("required_tools", []) != list(
                            required_tools
                        ):
                            raise HarnessError("a2a_invalid_artifact")
                        self._event(task, "a2a_input_required", remote)
                        artifacts = {}
                        for tool in required_tools:
                            value = await access.call(ToolName(tool))
                            # Selected authentic results only, not nested chart/tool payloads.
                            artifacts[tool] = StepArtifact(
                                evidence=value.evidence,
                                claims=value.claims,
                                reference_retrieval=value.reference_retrieval,
                            )
                        execute = EvidenceDelegation.model_validate(
                            {"phase": "execute", "task": task, "tool_artifacts": artifacts, **wire}
                        )
                        previous_id = remote.id
                        remote = await send(execute, remote.id)
                        if remote.id != previous_id:
                            raise HarnessError("a2a_invalid_artifact")
                        self._event(task, "a2a_resumed", remote, a2a_message_id=last_message_id)
                        remote = await poll(remote, TaskState.TASK_STATE_COMPLETED)
                        if len(remote.artifacts) != 1 or remote.artifacts[0].name != (
                            "medical-reference-v1" if reference_request else "medical-evidence-v2"
                        ):
                            raise HarnessError("a2a_invalid_artifact")
                        result = unpack(remote.artifacts[0].parts, AgentResult)
                        if (
                            (result.task_id, result.workflow_id, result.patient_id, result.agent)
                            != (
                                task.task_id,
                                task.workflow_id,
                                task.patient_id,
                                AgentName.MEDICAL_EVIDENCE,
                            )
                            or not isinstance(result.agent_output, MedicalEvidenceResult)
                            or result.agent_output.trace_id != task.trace_id
                            or result.agent_output.query != task.agent_input.query
                            or result.agent_output.focus != task.agent_input.focus
                            or result.agent_output.as_of != task.as_of
                            or result.model_generated
                            or result.tokens_used
                            or result.mcp_output is not None
                            or result.verification_request is not None
                            or result.verification_report is not None
                            or result.synthesis is not None
                            or result.review_packet is not None
                        ):
                            raise HarnessError("a2a_invalid_artifact")
                        if reference_request is not None:
                            supplied = artifacts[EVIDENCE_TOOLS[1]].reference_retrieval
                            if (
                                result.reference_retrieval is None
                                or supplied is None
                                or not exact_result(result.reference_retrieval, supplied)
                                or result.evidence
                                or result.claims
                                or result.agent_output.corpus != "external_reference"
                                or result.agent_output.reference_evidence_ids
                                != [r.evidence_id for r in supplied.results]
                            ):
                                raise HarnessError("a2a_invalid_artifact")
                        elif (
                            result.reference_retrieval is not None
                            or result.agent_output.corpus != "patient_clinical_records_and_notes"
                        ):
                            raise HarnessError("a2a_invalid_artifact")
                        for item in result.evidence:
                            if not any(
                                exact_result(item, supplied)
                                for artifact in artifacts.values()
                                for supplied in artifact.evidence
                            ):
                                raise HarnessError("a2a_invalid_artifact")
                        for claim in result.claims:
                            if not any(
                                exact_result(claim, supplied)
                                for artifact in artifacts.values()
                                for supplied in artifact.claims
                            ):
                                raise HarnessError("a2a_invalid_artifact")
                        self._event(task, "a2a_completed", remote)
                        done = True
                        return result
                    finally:
                        if not done and remote is not None:
                            try:
                                async with asyncio.timeout(1):
                                    cancelled = await client.cancel_task(
                                        CancelTaskRequest(id=remote.id)
                                    )
                                    if cancelled.status.state == TaskState.TASK_STATE_CANCELED:
                                        self._event(task, "a2a_cancelled", cancelled)
                            except (Exception, asyncio.CancelledError):
                                pass  # Best effort only; original failure/cancellation wins.
                        await client.close()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            code = (
                exc.code
                if isinstance(exc, HarnessError)
                else "a2a_timeout"
                if _transport_timeout(exc)
                else "a2a_invalid_artifact"
                if isinstance(exc, (ValidationError, ValueError, UnicodeError))
                else "a2a_unavailable"
            )
            try:
                self._event(original, "a2a_failed", error_code=code)
            except HarnessError:
                pass
            raise HarnessError(code) from None
