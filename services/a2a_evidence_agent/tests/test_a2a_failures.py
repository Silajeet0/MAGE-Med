"""Real SDK/TCP with explicitly faulty executors; not evidence/semantic acceptance."""

import asyncio
import socket
import threading
import time
from datetime import UTC, datetime
from uuid import uuid4

import pytest
import uvicorn
from a2a.helpers.proto_helpers import new_task
from a2a.server.tasks import TaskUpdater
from a2a.types.a2a_pb2 import TaskState
from mage_med_a2a_evidence_agent.server import EvidenceExecutor, create_service
from mage_med_agent_harness.a2a_client import HarnessA2AClient
from mage_med_agent_harness.a2a_protocol import pack, unpack
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.a2a import EvidenceDelegation
from mage_med_contracts.agents import AgentName
from mage_med_contracts.harness import AgentTask, StepArtifact
from pydantic import SecretStr
from starlette.middleware.base import BaseHTTPMiddleware

KEY = SecretStr("test-only-a2a-failure-path-key-at-least-32-chars")


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FaultExecutor(EvidenceExecutor):
    """Intentionally incorrect worker to test independent client validation."""

    def __init__(self, mode):
        super().__init__(10)
        self.mode = mode

    async def execute(self, context, event_queue):
        request = unpack(context.message.parts, EvidenceDelegation)
        metadata = {"trace_id": str(request.task.trace_id)}
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)
        if self.mode == "invalid_artifact" and request.phase == "prepare":
            await super().execute(context, event_queue)
            return
        if self.mode == "invalid_artifact":
            await updater.add_artifact([pack(StepArtifact())], name="medical-evidence-v2")
            await updater.update_status(TaskState.TASK_STATE_COMPLETED, metadata=metadata)
            return
        state = TaskState.TASK_STATE_SUBMITTED
        if self.mode == "extra_tool":
            state = TaskState.TASK_STATE_INPUT_REQUIRED
            metadata["required_tools"] = ["execute_medication_order"]
        elif self.mode == "failed":
            state = TaskState.TASK_STATE_FAILED
            metadata["error_code"] = "a2a_task_failed"
        initial = new_task(context.task_id, context.context_id, state)
        initial.metadata.update(metadata)
        await event_queue.enqueue_event(initial)
        if self.mode == "timeout":
            await asyncio.sleep(10)


@pytest.fixture
def fault_server():
    # Earlier API fixtures install a handler bound to their captured stderr.
    # Replace that closed stream and suppress SDK HTTP noise in these fault tests.
    from mage_med_backend.logging import configure_logging

    configure_logging("CRITICAL")
    servers = []

    def start(mode):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        advertised = f"http://127.0.0.1:{port + 1}" if mode == "invalid_card" else origin
        app = create_service(advertised, KEY, executor=FaultExecutor(mode))
        if mode == "discovery_timeout":

            async def delayed_card(request, call_next):
                if request.url.path == "/.well-known/agent-card.json":
                    await asyncio.sleep(2)
                return await call_next(request)

            app.add_middleware(BaseHTTPMiddleware, dispatch=delayed_card)
        server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, log_level="critical")
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.02)
        assert server.started
        servers.append((server, thread, listener))
        return origin

    yield start
    for server, thread, listener in servers:
        server.should_exit = True
        thread.join(8)
        listener.close()
        assert not thread.is_alive()


class EmptyApprovedTools:
    def __init__(self):
        self.calls = []

    async def call(self, tool, *, patient_id=None):
        self.calls.append(tool)
        return StepArtifact()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "mode,code",
    [
        ("timeout", "a2a_timeout"),
        ("extra_tool", "a2a_invalid_artifact"),
        ("invalid_artifact", "a2a_invalid_artifact"),
        ("failed", "a2a_task_failed"),
        ("invalid_card", "a2a_invalid_card"),
    ],
)
async def test_bounded_timeout_failures_bad_card_and_artifact_no_scope_expansion(
    fault_server, mode, code
):
    origin = fault_server(mode)
    events = []
    client = HarnessA2AClient(
        origin,
        KEY,
        timeout_seconds=2 if mode == "timeout" else 5,
        trace=lambda task, event, fields: events.append((event, fields)),
    )
    task = AgentTask(
        task_id=uuid4(),
        workflow_id=uuid4(),
        patient_id=uuid4(),
        trace_id=uuid4(),
        agent=AgentName.MEDICAL_EVIDENCE,
        step_id="medical_evidence",
        remaining_tokens=0,
        as_of=datetime.now(UTC),
    )
    access = EmptyApprovedTools()
    started = time.monotonic()
    with pytest.raises(HarnessError, match=code):
        await client.delegate(task, access)
    assert time.monotonic() - started < 5
    if mode != "invalid_artifact":
        assert not access.calls
    if mode in {"timeout", "extra_tool"}:
        assert any(event == "a2a_submitted" for event, _ in events)
        assert any(event == "a2a_cancelled" for event, _ in events)
    assert any(event == "a2a_failed" for event, _ in events)


@pytest.mark.anyio
async def test_discovery_timeout_never_reports_cancellation_of_an_unknown_task(fault_server):
    origin = fault_server("discovery_timeout")
    events = []
    client = HarnessA2AClient(
        origin, KEY, timeout_seconds=0.2, trace=lambda task, event, fields: events.append(event)
    )
    task = AgentTask(
        task_id=uuid4(),
        workflow_id=uuid4(),
        patient_id=uuid4(),
        trace_id=uuid4(),
        agent=AgentName.MEDICAL_EVIDENCE,
        step_id="medical_evidence",
        remaining_tokens=0,
        as_of=datetime.now(UTC),
    )
    access = EmptyApprovedTools()
    started = time.monotonic()
    with pytest.raises(HarnessError, match="a2a_timeout"):
        await client.delegate(task, access)
    assert time.monotonic() - started < 2
    assert "a2a_failed" in events and "a2a_submitted" not in events
    assert "a2a_cancelled" not in events and not access.calls
