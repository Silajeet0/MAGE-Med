"""Real SDK + independent process; fixture spans here test serialization, not hybrid inference."""

import json
import logging
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.helpers.proto_helpers import new_message
from a2a.types.a2a_pb2 import CancelTaskRequest, GetTaskRequest, Role, SendMessageRequest, TaskState
from a2a.utils.errors import TaskNotFoundError
from google.protobuf.json_format import MessageToDict
from httpx2 import AsyncClient
from mage_med_agent_harness.a2a_client import HarnessA2AClient
from mage_med_agent_harness.a2a_protocol import DelegationSigner, digest, pack, unpack
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.a2a import EVIDENCE_TOOLS, DelegationGrant, EvidenceDelegation
from mage_med_contracts.agents import AgentName
from mage_med_contracts.harness import AgentTask, StepArtifact, ToolName
from mage_med_evaluation.runner import load_suite
from pydantic import SecretStr

ROOT = Path(__file__).resolve().parents[3]
_, CATALOG, CASES = load_suite(ROOT / "data/synthetic/evidence_verification/v1")
CASE = CASES.cases[0]
SOURCE = next(
    item for item in CATALOG.sources if item.evidence_id == CASE.request.evidence[0].evidence_id
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def task():
    return AgentTask(
        task_id=uuid4(),
        workflow_id=uuid4(),
        patient_id=CASE.patient_id,
        trace_id=uuid4(),
        agent=AgentName.MEDICAL_EVIDENCE,
        step_id="medical_evidence",
        remaining_tokens=0,
        as_of=datetime(2026, 11, 27, tzinfo=UTC),
    )


class SelectedFixtureTools:
    """Explicit protocol fixture adapter; actual GraphRAG acceptance lives in backend tests."""

    def __init__(self):
        self.calls = []

    async def call(self, tool, *, patient_id=None):
        self.calls.append(tool)
        assert tool.value in EVIDENCE_TOOLS
        return StepArtifact(evidence=[SOURCE], claims=CASE.request.claims)


@pytest.mark.anyio
async def test_real_independent_process_discovery_task_resume_artifact_and_traces(
    a2a_process, tmp_path, caplog
):
    origin, key, pid = a2a_process
    caplog.set_level(logging.DEBUG)
    events = []
    client = HarnessA2AClient(
        origin,
        SecretStr(key),
        timeout_seconds=15,
        trace=lambda task, event, fields: events.append((event, fields)),
    )
    access = SelectedFixtureTools()
    result = await client.delegate(task(), access)
    assert result.agent == AgentName.MEDICAL_EVIDENCE and result.evidence == [SOURCE]
    assert result.agent_output.review_status == "pending_clinician_review"
    assert access.calls == [ToolName.MCP_GRAPH, ToolName.MCP_EVIDENCE]
    assert {event for event, _ in events} >= {
        "a2a_discovered",
        "a2a_submitted",
        "a2a_input_required",
        "a2a_resumed",
        "a2a_completed",
    }
    assert pid != os.getpid()
    assert SOURCE.content not in json.dumps(events, default=str)
    assert SOURCE.content not in caplog.text
    assert str(CASE.patient_id) not in caplog.text
    assert key not in caplog.text
    (tmp_path / "a2a-protocol-report.json").write_text(
        json.dumps(
            {
                "status": "run",
                "sdk": "a2a-sdk==1.3.1",
                "protocol_version": "1.0",
                "service_launcher_pid": pid,
                "caller_pid": os.getpid(),
                "independent_process": True,
                "synthetic": True,
                "input_sources": "versioned_protocol_fixture_not_live_graphrag",
                "events": [event for event, _ in events],
                "review_required": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


@pytest.mark.anyio
async def test_sdk_task_get_cancel_owner_isolation_and_error_sanitization(a2a_process):
    origin, key, _ = a2a_process
    current = task()
    request = EvidenceDelegation(phase="prepare", task=current)
    adapter = HarnessA2AClient(origin, SecretStr(key), timeout_seconds=10, trace=lambda *args: None)
    async with AsyncClient(trust_env=False, timeout=10) as http:
        adapter.authorize(http, request)
        card = await A2ACardResolver(http, origin).get_agent_card()
        sdk = ClientFactory(ClientConfig(streaming=False, httpx_client=http)).create(card)
        message = new_message(
            [pack(request)], role=Role.ROLE_USER, context_id=str(current.workflow_id)
        )
        responses = [
            response
            async for response in sdk.send_message(
                SendMessageRequest(message=message, metadata={"trace_id": str(current.trace_id)})
            )
        ]
        remote = responses[0].task
        assert remote.status.state == TaskState.TASK_STATE_INPUT_REQUIRED
        fetched = await sdk.get_task(GetTaskRequest(id=remote.id))
        assert fetched.id == remote.id and int(fetched.metadata["worker_pid"]) != os.getpid()
        other = task()
        adapter.authorize(http, EvidenceDelegation(phase="prepare", task=other))
        with pytest.raises(TaskNotFoundError):
            await sdk.get_task(GetTaskRequest(id=remote.id))
        adapter.authorize(http, request)
        cancelled = await sdk.cancel_task(CancelTaskRequest(id=remote.id))
        assert cancelled.status.state == TaskState.TASK_STATE_CANCELED
        assert (
            await sdk.get_task(GetTaskRequest(id=remote.id))
        ).status.state == TaskState.TASK_STATE_CANCELED
        await sdk.close()


@pytest.mark.anyio
async def test_scope_tamper_expiry_unknown_tool_and_malformed_protocol_are_denied(a2a_process):
    origin, key, _ = a2a_process
    request = EvidenceDelegation(phase="prepare", task=task())
    signer = DelegationSigner(SecretStr(key))
    grant = DelegationGrant(
        patient_id=request.task.patient_id,
        workflow_id=request.task.workflow_id,
        agent_task_id=request.task.task_id,
        trace_id=request.task.trace_id,
        payload_sha256=digest(request.model_dump_json()),
        expires_at=int(time.time()) + 30,
    )
    async with AsyncClient(trust_env=False) as http:
        for token in ("forged", signer.sign(grant.model_copy(update={"expires_at": 1}))):
            response = await http.post(
                origin + "/a2a",
                headers={"Authorization": "Bearer " + token},
                json={"method": "GetTask"},
            )
            assert response.status_code == 403
        headers = {"Authorization": "Bearer " + signer.sign(grant), "A2A-Version": "1.0"}
        denied = await http.post(
            origin + "/a2a", headers=headers, json={"method": "execute_medication_order"}
        )
        assert denied.status_code == 403
        malformed = await http.post(
            origin + "/a2a",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": "synthetic",
                "method": "SendMessage",
                "params": {"clinical_private_value": "DO NOT ECHO THIS TEXT"},
            },
        )
        assert "DO NOT ECHO THIS TEXT" not in malformed.text
        tampered = request.model_copy(
            update={"task": request.task.model_copy(update={"patient_id": uuid4()})}
        )
        card = await A2ACardResolver(http, origin).get_agent_card()
        http.headers.update(headers)
        sdk = ClientFactory(ClientConfig(streaming=False, httpx_client=http)).create(card)
        message = new_message(
            [pack(tampered)], role=Role.ROLE_USER, context_id=str(request.task.workflow_id)
        )
        result = [
            r
            async for r in sdk.send_message(
                SendMessageRequest(
                    message=message, metadata={"trace_id": str(request.task.trace_id)}
                )
            )
        ]
        assert result[0].task.status.state == TaskState.TASK_STATE_FAILED
        assert not result[0].task.artifacts
        await sdk.close()


def test_wire_round_trip_preserves_exact_integer_medical_values_and_scopes():
    original = StepArtifact(evidence=[SOURCE], claims=CASE.request.claims)
    assert unpack([pack(original)], StepArtifact).model_dump() == original.model_dump()
    message = MessageToDict(new_message([pack(original)]))
    assert isinstance(message["parts"][0]["data"], dict)


@pytest.mark.anyio
async def test_unavailable_agent_never_invokes_local_tools():
    import socket

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    listener.close()
    access = SelectedFixtureTools()
    client = HarnessA2AClient(
        f"http://127.0.0.1:{port}",
        SecretStr("synthetic-private-key-at-least-32-chars"),
        timeout_seconds=5,
        trace=lambda *args: None,
    )
    with pytest.raises(HarnessError, match="a2a_unavailable"):
        await client.delegate(task(), access)
    assert access.calls == []
