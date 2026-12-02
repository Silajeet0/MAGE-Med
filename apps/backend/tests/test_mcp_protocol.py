"""Genuine SDK discovery/invocation over loopback HTTP and actual SQLite reads."""

import asyncio
import json
import os
import socket
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

import pytest
import uvicorn
from embedding_helpers import make_engine
from httpx2 import AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app
from mage_med_contracts.harness import CreateWorkflowRequest, ExecutionStatus
from mage_med_contracts.mcp import (
    INPUT_MODELS,
    McpGrant,
    McpToolName,
    McpToolOutput,
    PatientToolInput,
)
from mage_med_mcp.security import McpBoundaryError
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import RequestParamsMeta
from pydantic import SecretStr

SIGNER_KEY = "test-only-mcp-signer-key-at-least-32-chars"
API_TOKEN = "test-only-harness-token-at-least-32-chars"


@pytest.fixture
def mcp_server(tmp_path, a2a_process):
    engine, scope = make_engine(tmp_path, dataset_id="mcp-protocol-synthetic")
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    real_retrieval = (
        os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") == "1"
        and os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") == "1"
    )
    settings = Settings(
        database_url=str(engine.url),
        harness_api_token=SecretStr(API_TOKEN),
        mcp_signing_key=SecretStr(SIGNER_KEY),
        mcp_endpoint=f"http://127.0.0.1:{port}/mcp",
        harness_timeout_seconds=120,
        harness_step_timeout_seconds=30,
        mcp_timeout_seconds=120 if real_retrieval else 10,
        a2a_endpoint=a2a_process[0],
        a2a_signing_key=SecretStr(a2a_process[1]),
        a2a_timeout_seconds=180 if real_retrieval else 60,
    )
    app = create_app(settings)
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False, log_level="critical")
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            break
        if not thread.is_alive():
            raise AssertionError("real MCP HTTP server failed startup")
        time.sleep(0.025)
    assert server.started, "real MCP HTTP server startup timed out"
    service = app.state.harness_service
    pending = service.create(
        scope.patient_id,
        CreateWorkflowRequest(
            workflow_name="mcp_source_review",
            idempotency_key=uuid4(),
            as_of=datetime(2026, 11, 26, tzinfo=UTC),
        ),
        actor_id="unit-protocol-owner",
    )
    state = service.harness._save(
        pending,
        status=ExecutionStatus.RUNNING,
        deadline_at=datetime.now(UTC) + timedelta(seconds=120),
    )
    context = state.context
    grant = McpGrant(
        workflow_id=context.workflow_id,
        patient_id=context.patient_id,
        trace_id=context.trace_id,
        tools=list(McpToolName),
        expires_at=int(time.time()) + 100,
    )
    yield app, service, context, grant, f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(8)
    listener.close()
    engine.dispose()
    assert not thread.is_alive(), "MCP server did not shut down cleanly"


def meta(context):
    return cast(RequestParamsMeta, {"mage_med_trace_id": str(context.trace_id)})


@pytest.mark.anyio
async def test_official_sdk_discovers_five_schemas_and_reads_real_patient_data(mcp_server):
    _, service, context, grant, base = mcp_server
    token = service.mcp_signer.sign(grant)
    before = service.sources.snapshot(context.patient_id).fingerprint
    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False) as http:
        async with Client(streamable_http_client(base + "/mcp", http_client=http)) as client:
            tools = (await client.list_tools()).tools
            assert len(tools) == 5 and {tool.name for tool in tools} == {
                name.value for name in McpToolName
            }
            assert client.server_info.name == "mage-med-clinical-context"
            for tool in tools:
                assert tool.input_schema == INPUT_MODELS[McpToolName(tool.name)].model_json_schema()
                assert tool.output_schema == McpToolOutput.model_json_schema()
                assert tool.annotations.read_only_hint and not tool.annotations.destructive_hint
            for name in (McpToolName.SUMMARY, McpToolName.OBSERVATIONS, McpToolName.NOTES):
                result = await client.call_tool(
                    name.value, {"patient_id": str(context.patient_id)}, meta=meta(context)
                )
                assert not result.is_error, result.content
                output = McpToolOutput.model_validate(result.structured_content)
                assert (
                    output.patient_id == context.patient_id and output.trace_id == context.trace_id
                )
                assert (
                    output.synthetic
                    and output.evidence
                    and output.review_status == "pending_clinician_review"
                )
                if name == McpToolName.SUMMARY:
                    assert output.summary.observation_count > 0
                elif name == McpToolName.OBSERVATIONS:
                    assert output.observations.items[0].source.source_artifact_id
                else:
                    assert output.notes.items and any(item.content for item in output.evidence)
            events = service.store.traces(context.patient_id, context.workflow_id)
            assert sum(event.event == "mcp_server_call" for event in events) == 3
            assert all(event.trace_id == context.trace_id for event in events)
            assert all(
                event.protocol_version == client.protocol_version
                for event in events
                if event.event == "mcp_server_call"
            )
    assert service.sources.snapshot(context.patient_id).fingerprint == before


@pytest.mark.anyio
async def test_protocol_invalid_arguments_wrong_patient_allowlist_and_trace_are_denied(
    mcp_server, monkeypatch
):
    app, service, context, grant, base = mcp_server
    token = service.mcp_signer.sign(grant)
    called = []
    original = app.state.clinical_data_service.get_notes

    def spy(*args, **kwargs):
        called.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(app.state.clinical_data_service, "get_notes", spy)
    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False) as http:
        async with Client(streamable_http_client(base + "/mcp", http_client=http)) as client:
            for arguments in (
                {"patient_id": "not-a-uuid"},
                {"patient_id": str(context.patient_id), "limit": True},
                {"patient_id": str(context.patient_id), "limit": 999},
                {"patient_id": str(context.patient_id), "sql": "PRIVATE-INVALID-INPUT"},
            ):
                result = await client.call_tool(
                    McpToolName.NOTES.value, arguments, meta=meta(context)
                )
                assert result.is_error and result.content[0].text == "mcp_invalid_arguments"
                assert "PRIVATE" not in str(result.content)
            wrong = await client.call_tool(
                McpToolName.NOTES.value, {"patient_id": str(uuid4())}, meta=meta(context)
            )
            assert wrong.is_error and wrong.content[0].text == "mcp_scope_denied"
            denied = await client.call_tool(
                "prescribe_medication", {"patient_id": str(context.patient_id)}, meta=meta(context)
            )
            assert denied.is_error and denied.content[0].text == "mcp_tool_denied"
            wrong_trace = await client.call_tool(
                McpToolName.NOTES.value,
                {"patient_id": str(context.patient_id)},
                meta=cast(RequestParamsMeta, {"mage_med_trace_id": str(uuid4())}),
            )
            assert wrong_trace.is_error and wrong_trace.content[0].text == "mcp_scope_denied"
    assert not called
    traces = json.dumps(
        [
            event.model_dump(mode="json")
            for event in service.store.traces(context.patient_id, context.workflow_id)
        ]
    )
    assert "PRIVATE" not in traces and token not in traces and str(context.patient_id) not in traces


@pytest.mark.anyio
async def test_transport_rejects_missing_forged_and_expired_credentials(mcp_server):
    _, service, context, grant, base = mcp_server
    async with AsyncClient(trust_env=False) as client:
        for token in (
            None,
            "forged",
            service.mcp_signer.sign(grant.model_copy(update={"expires_at": 0})),
        ):
            response = await client.post(
                base + "/mcp",
                json={},
                headers={"Authorization": "Bearer " + token} if token else {},
            )
            assert response.status_code == 401
        source_only = service.create(
            context.patient_id,
            CreateWorkflowRequest(idempotency_key=uuid4(), as_of=datetime.now(UTC)),
            actor_id="unit-scope",
        )
        active = service.harness._save(
            source_only,
            status=ExecutionStatus.RUNNING,
            deadline_at=datetime.now(UTC) + timedelta(seconds=20),
        )
        other_grant = grant.model_copy(
            update={"workflow_id": active.context.workflow_id, "trace_id": active.context.trace_id}
        )
        response = await client.post(
            base + "/mcp",
            json={},
            headers={"Authorization": "Bearer " + service.mcp_signer.sign(other_grant)},
        )
        assert (
            response.status_code == 403
        )  # Server independently refuses unsupported workflow grants.
    service.harness.cancel(context.patient_id, context.workflow_id)
    async with AsyncClient(trust_env=False) as client:
        response = await client.post(
            base + "/mcp",
            json={},
            headers={"Authorization": "Bearer " + service.mcp_signer.sign(grant)},
        )
        assert response.status_code == 403


@pytest.mark.anyio
async def test_harness_sdk_client_invokes_and_unavailable_server_never_returns_fallback(mcp_server):
    _, service, context, _, _ = mcp_server
    output = await service.mcp_client.invoke(
        context, McpToolName.SUMMARY, PatientToolInput(patient_id=context.patient_id)
    )
    assert output.summary.patient_id == context.patient_id
    assert {
        event.event for event in service.store.traces(context.patient_id, context.workflow_id)
    } >= {"mcp_discovered", "mcp_client_call", "mcp_server_call"}
    unused = socket.socket()
    unused.bind(("127.0.0.1", 0))
    port = unused.getsockname()[1]
    unused.close()
    service.mcp_client.endpoint = f"http://127.0.0.1:{port}/mcp"
    with pytest.raises(McpBoundaryError, match="mcp_unavailable"):
        await service.mcp_client.invoke(
            context, McpToolName.SUMMARY, PatientToolInput(patient_id=context.patient_id)
        )


@pytest.mark.anyio
@pytest.mark.parametrize("client_deadline", [0.02, 0.06, 0.12])
async def test_actual_tool_timeout_is_explicit_and_client_deadline_is_bounded(
    mcp_server, monkeypatch, client_deadline
):
    app, service, context, grant, base = mcp_server
    original = app.state.clinical_data_service.get_patient

    def slow(*args, **kwargs):
        time.sleep(0.3)
        return original(*args, **kwargs)

    monkeypatch.setattr(app.state.clinical_data_service, "get_patient", slow)
    app.state.mcp_server.timeout_seconds = 0.02
    async with AsyncClient(
        headers={"Authorization": "Bearer " + service.mcp_signer.sign(grant)}, trust_env=False
    ) as http:
        async with Client(streamable_http_client(base + "/mcp", http_client=http)) as client:
            result = await client.call_tool(
                McpToolName.SUMMARY.value,
                {"patient_id": str(context.patient_id)},
                meta=meta(context),
            )
            assert result.is_error and result.content[0].text == "mcp_timeout"
    app.state.mcp_server.timeout_seconds = 10
    service.mcp_client.timeout_seconds = client_deadline
    started = time.perf_counter()
    with pytest.raises(McpBoundaryError, match="mcp_timeout"):
        await service.mcp_client.invoke(
            context, McpToolName.SUMMARY, PatientToolInput(patient_id=context.patient_id)
        )
    assert time.perf_counter() - started < 2
    await asyncio.sleep(0.35)  # An in-flight read may finish; its result is discarded.


@pytest.mark.anyio
async def test_registered_unit_agent_uses_mcp_only_through_its_harness_capability(mcp_server):
    from dataclasses import replace

    from mage_med_agent_harness.registry import WorkflowStep
    from mage_med_contracts.harness import AgentName, AgentResult, ToolName, ToolPermission

    _, service, context, _, base = mcp_server

    async def unit_agent(task, access):
        packet = await access.call(ToolName.MCP_SUMMARY)
        return AgentResult(
            **packet.model_dump(),
            task_id=task.task_id,
            workflow_id=task.workflow_id,
            patient_id=task.patient_id,
            agent=task.agent,
        )

    # Explicit isolated replacement; the application now registers the real Context Agent.
    service.registry.agents.pop(AgentName.CONTEXT)
    service.registry.agent_capabilities.pop(AgentName.CONTEXT)
    service.registry.register_agent(AgentName.CONTEXT, unit_agent)
    original = service.registry.workflows["mcp_source_review"]
    service.registry.workflows[original.name] = replace(
        original,
        steps=(WorkflowStep("unit-agent-mcp", agent=AgentName.STRUCTURED),),
        permissions=(ToolPermission(tool=ToolName.MCP_SUMMARY, agent=AgentName.STRUCTURED),),
    )
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    async with AsyncClient(base_url=base, headers=headers, timeout=30, trust_env=False) as http:
        path = f"/api/v1/patients/{context.patient_id}/workflows"
        created = (
            await http.post(
                path,
                json={
                    "workflow_name": "mcp_source_review",
                    "idempotency_key": str(uuid4()),
                    "as_of": "2026-11-26T00:00:00Z",
                },
            )
        ).json()
        run_id = created["context"]["workflow_id"]
        finished = (await http.post(path + "/" + run_id + "/execute")).json()
        assert finished["status"] == "AWAITING_REVIEW", finished.get("error_code")
        assert finished["steps_used"] == 3 and finished["tool_calls"] == 1
        trace = (await http.get(path + "/" + run_id + "/trace")).json()
        assert any(event["event"] == "mcp_server_call" for event in trace)


@pytest.mark.anyio
async def test_unavailable_mcp_workflow_persists_failure_with_no_direct_read_fallback(mcp_server):
    _, service, context, _, base = mcp_server
    unused = socket.socket()
    unused.bind(("127.0.0.1", 0))
    port = unused.getsockname()[1]
    unused.close()
    service.mcp_client.endpoint = f"http://127.0.0.1:{port}/mcp"
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    async with AsyncClient(base_url=base, headers=headers, trust_env=False) as http:
        path = f"/api/v1/patients/{context.patient_id}/workflows"
        created = await http.post(
            path,
            json={
                "workflow_name": "mcp_source_review",
                "idempotency_key": str(uuid4()),
                "as_of": "2026-11-26T00:00:00Z",
            },
        )
        assert created.status_code == 200
        run_id = created.json()["context"]["workflow_id"]
        result = await http.post(path + "/" + run_id + "/execute")
        assert result.status_code == 200 and result.json()["status"] == "FAILED"
        assert result.json()["error_code"] == "mcp_unavailable"
        assert not (await http.get(path + "/" + run_id + "/artifacts")).json()


@pytest.mark.anyio
@pytest.mark.neo4j_smoke
@pytest.mark.embedding_model
async def test_all_five_mcp_tools_in_real_harness_with_actual_neo4j_and_faiss(mcp_server, tmp_path):
    if (
        os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1"
        or os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1"
    ):
        pytest.skip("not run: enable real Neo4j and explicitly cached embedding weights")
    from mage_med_backend.graph_sync import GraphSyncService
    from mage_med_contracts.embeddings import EmbeddingScope

    app, service, context, _, base = mcp_server
    before = service.sources.snapshot(context.patient_id).fingerprint
    graph = app.state.retrieval_service.graph
    GraphSyncService(service.engine, graph).synchronize(patient_id=context.patient_id)
    embeddings = app.state.embedding_service
    assert embeddings.provider.spec.model_id == "sentence-transformers/all-MiniLM-L6-v2"
    embeddings.build(EmbeddingScope(kind="patient", patient_id=context.patient_id))
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    async with AsyncClient(base_url=base, headers=headers, timeout=120, trust_env=False) as http:
        path = f"/api/v1/patients/{context.patient_id}/workflows"
        created = await http.post(
            path,
            json={
                "workflow_name": "mcp_source_review",
                "idempotency_key": str(uuid4()),
                "as_of": "2026-11-26T00:00:00Z",
            },
        )
        created.raise_for_status()
        run_id = created.json()["context"]["workflow_id"]
        result = await http.post(path + "/" + run_id + "/execute")
        result.raise_for_status()
        state = result.json()
        assert state["status"] == "AWAITING_REVIEW", state.get("error_code")
        artifacts = (await http.get(path + "/" + run_id + "/artifacts")).json()
        assert len(artifacts) == 5 and state["steps_used"] == 10 and state["tool_calls"] == 5
        assert any(item["graph_relationships"] for item in artifacts[3]["evidence"])
        assert any("vector" in item["retrieval_methods"] for item in artifacts[4]["evidence"])
        trace = (await http.get(path + "/" + run_id + "/trace")).json()
        assert (
            sum(
                event["event"] == "mcp_server_call" and event["error_code"] is None
                for event in trace
            )
            == 5
        )
        assert {event["mcp_tool"] for event in trace if event["event"] == "mcp_server_call"} == {
            name.value for name in McpToolName
        }
        assert all(event["trace_id"] == state["context"]["trace_id"] for event in trace)
        view = (await http.get(path + "/" + run_id)).json()
        assert view["verification"]["reference_integrity"] == "passed"
        assert view["verification"]["factual_entailment"] == "requires_human_review"
        assert view["review"]["status"] == "pending"
    assert service.sources.snapshot(context.patient_id).fingerprint == before
    report = {
        "status": "run",
        "synthetic": True,
        "sdk": "mcp==2.3.0",
        "protocol_versions": sorted(
            {event["protocol_version"] for event in trace if event["protocol_version"]}
        ),
        "tools_called": sorted({event["mcp_tool"] for event in trace if event["mcp_tool"]}),
        "trace_events": len(trace),
        "steps_used": state["steps_used"],
        "tool_calls": state["tool_calls"],
        "state": state["status"],
        "model": embeddings.provider.spec.model_dump(mode="json"),
        "canonical_sources_unchanged": True,
        "human_review_required": True,
    }
    (tmp_path / "mcp-live-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
