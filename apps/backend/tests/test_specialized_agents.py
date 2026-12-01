"""Real harness, SQLite and MCP acceptance; heavy gate uses genuine graph/vectors."""

import asyncio
import json
import os
import socket
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from mage_med_agent_harness.state import HarnessError
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.verification.service import VerificationService
from mage_med_contracts.agents import AgentInput, AgentName
from mage_med_contracts.harness import CreateWorkflowRequest, ExecutionPolicy, ToolName
from mage_med_contracts.verification import EvidenceReference, VerificationClaim
from test_mcp_protocol import API_TOKEN
from test_mcp_protocol import mcp_server as _protocol_fixture
from test_verification import verified_store as _source_fixture

mcp_server = _protocol_fixture
verified_store = _source_fixture


def create(service, patient_id, workflow, inputs=None, *, as_of=None):
    return service.create(
        patient_id,
        CreateWorkflowRequest(
            workflow_name=workflow,
            idempotency_key=uuid4(),
            as_of=as_of or datetime(2026, 11, 26, tzinfo=UTC),
            agent_input=inputs or AgentInput(),
        ),
        actor_id="synthetic-agent-reviewer",
    )


@pytest.mark.anyio
async def test_context_agent_independently_uses_real_mcp_and_stops_for_review(mcp_server):
    _, service, context, _, base = mcp_server
    before = service.sources.snapshot(context.patient_id).fingerprint
    # Zero model tokens are sufficient for these deterministic agents.
    definition = service.registry.workflows["clinical_context"]
    from dataclasses import replace

    service.registry.workflows["clinical_context"] = replace(
        definition, policy=definition.policy.model_copy(update={"max_tokens": 0})
    )
    pending = create(service, context.patient_id, "clinical_context")
    state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert state.status == "AWAITING_REVIEW", state.error_code
    assert state.tool_calls == 3 and state.steps_used == 5 and state.tokens_used == 0
    artifacts = service.store.artifacts(context.patient_id, state.context.workflow_id)
    output = artifacts[0].agent_output
    assert output.agent == AgentName.CONTEXT and output.timeline
    assert any(item.content for item in artifacts[0].evidence)
    assert any(item.structured_fact for item in artifacts[0].evidence)
    assert output.trace_id == state.context.trace_id
    traces = service.store.traces(context.patient_id, state.context.workflow_id)
    assert sum(event.event == "mcp_server_call" for event in traces) == 3
    assert all(event.trace_id == state.context.trace_id for event in traces)
    assert service.sources.snapshot(context.patient_id).fingerprint == before
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    path = f"/api/v1/patients/{context.patient_id}/workflows/agents"
    async with AsyncClient(base_url=base, trust_env=False) as client:
        assert (await client.get(path)).status_code == 401
        response = await client.get(path, headers=headers)
        assert response.status_code == 200
        assert {item["agent"] for item in response.json()} == {role.value for role in AgentName}
        assert len(service.registry.agents) == 3


@pytest.mark.anyio
async def test_context_as_of_excludes_future_notes_and_records(mcp_server):
    _, service, context, _, _ = mcp_server
    pending = create(
        service, context.patient_id, "clinical_context", as_of=datetime(2020, 1, 1, tzinfo=UTC)
    )
    state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert state.status == "FAILED" and state.error_code == "insufficient_evidence"
    artifact = service.store.artifacts(context.patient_id, state.context.workflow_id)[0]
    assert artifact.agent_output.status == "abstained" and not artifact.evidence


@pytest.mark.anyio
@pytest.mark.parametrize("workflow", ["clinical_context", "medical_evidence"])
async def test_agent_mcp_unavailable_is_failed_without_a_direct_read_fallback(mcp_server, workflow):
    _, service, context, _, _ = mcp_server
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    listener.close()
    service.mcp_client.endpoint = f"http://127.0.0.1:{port}/mcp"
    pending = create(service, context.patient_id, workflow)
    state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert state.status == "FAILED" and state.error_code == "mcp_unavailable"
    assert not service.store.artifacts(context.patient_id, state.context.workflow_id)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "scenario",
    ["valid", "nonexistent", "foreign", "unsupported", "missing_citation", "forged_owner"],
)
async def test_verification_agent_independently_resolves_actual_sources_and_rejects_bad_claims(
    verified_store, scenario
):
    engine, patient, _, sources, note, foreign = verified_store
    service = HarnessService(
        engine, sources, VerificationService(sources), policy=ExecutionPolicy(max_tokens=0)
    )
    selected = foreign if scenario in {"foreign", "forged_owner"} else note
    ref = EvidenceReference.from_evidence(selected)
    if scenario == "nonexistent":
        ref = ref.model_copy(update={"record_id": uuid4()})
    elif scenario == "forged_owner":
        ref = ref.model_copy(update={"patient_id": patient})
    claim = VerificationClaim(
        claim_id="synthetic-check",
        kind="source_quote",
        text=selected.content,
        citations=[] if scenario == "missing_citation" else [selected.evidence_id],
        patient_id=patient,
    )
    if scenario == "unsupported":
        claim = claim.model_copy(update={"text": "A fabricated unsupported statement."})
    before = sources.snapshot(patient).fingerprint
    pending = create(service, patient, "verification", AgentInput(references=[ref], claims=[claim]))
    state = await service.harness.execute(patient, pending.context.workflow_id)
    assert state.status == ("AWAITING_REVIEW" if scenario == "valid" else "FAILED"), (
        state.error_code
    )
    artifact = service.store.artifacts(patient, state.context.workflow_id)[0]
    report = artifact.agent_output.report
    assert report.reference_integrity == ("passed" if scenario == "valid" else "failed")
    if scenario in {"foreign", "forged_owner"}:
        assert "patient_scope_violation" in {issue.code for issue in report.issues}
        assert not artifact.evidence  # Foreign content is never returned from canonical storage.
    assert artifact.agent_output.trace_id == state.context.trace_id
    assert state.tool_calls == 1 and state.tokens_used == 0
    assert sources.snapshot(patient).fingerprint == before
    await service.harness.close()


@pytest.mark.anyio
@pytest.mark.neo4j_smoke
@pytest.mark.embedding_model
async def test_all_three_agents_real_harness_mcp_graph_faiss_and_independent_evidence(
    mcp_server, tmp_path
):
    if (
        os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1"
        or os.getenv("MAGE_MED_RUN_EMBEDDING_MODEL") != "1"
    ):
        pytest.skip("not run: requires explicitly enabled real Neo4j and cached embedding weights")
    from mage_med_backend.graph_sync import GraphSyncService
    from mage_med_contracts.embeddings import EmbeddingScope

    app, service, context, _, _ = mcp_server
    before = service.sources.snapshot(context.patient_id).fingerprint
    GraphSyncService(service.engine, app.state.retrieval_service.graph).synchronize(
        patient_id=context.patient_id
    )
    app.state.embedding_service.build(EmbeddingScope(kind="patient", patient_id=context.patient_id))

    # A poisoned LLM boundary proves deterministic agent execution does not invoke it.
    async def forbidden_model(*args, **kwargs):
        raise AssertionError("these deterministic agents must not invoke an LLM")

    app.state.synthesis_service.synthesize = forbidden_model
    reports = []
    for workflow in ("medical_evidence", "three_agent_review"):
        pending = create(service, context.patient_id, workflow)
        state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
        assert state.status == "AWAITING_REVIEW", state.error_code
        artifacts = service.store.artifacts(context.patient_id, state.context.workflow_id)
        roles = [item.agent_output.agent for item in artifacts]
        assert roles == (
            [AgentName.MEDICAL_EVIDENCE] if workflow == "medical_evidence" else list(AgentName)
        )
        evidence = next(
            item for item in artifacts if item.agent_output.agent == AgentName.MEDICAL_EVIDENCE
        )
        assert any(item.graph_relationships for item in evidence.evidence)
        assert any("vector" in item.retrieval_methods for item in evidence.evidence)
        traces = service.store.traces(context.patient_id, state.context.workflow_id)
        assert all(event.trace_id == state.context.trace_id for event in traces)
        assert sum(event.event == "mcp_server_call" for event in traces) == (
            2 if workflow == "medical_evidence" else 5
        )
        assert state.tool_calls == (2 if workflow == "medical_evidence" else 6)
        assert state.steps_used == (4 if workflow == "medical_evidence" else 12)
        assert any(event.event == "a2a_discovered" for event in traces)
        assert any(event.event == "a2a_completed" for event in traces)
        assert all(item.review_status == "pending_clinician_review" for item in artifacts)
        reports.append(
            {
                "workflow": workflow,
                "state": state.status,
                "agents": roles,
                "trace_events": len(traces),
                "tool_calls": state.tool_calls,
                "steps": state.steps_used,
                "tokens_used": state.tokens_used,
            }
        )
    assert sources_unchanged(service, context, before)
    (tmp_path / "three-agents-live-report.json").write_text(
        json.dumps(
            {
                "status": "run",
                "synthetic": True,
                "canonical_sources_unchanged": True,
                "model_used": False,
                "human_review_required": True,
                "workflows": reports,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def sources_unchanged(service, context, before):
    return service.sources.snapshot(context.patient_id).fingerprint == before


@pytest.mark.anyio
@pytest.mark.parametrize("scenario", ["denied_tool", "budget", "timeout", "wrong_trace"])
async def test_production_agent_capabilities_budgets_deadlines_and_result_scope(
    mcp_server, scenario
):
    from dataclasses import replace

    _, service, context, _, _ = mcp_server
    definition = service.registry.workflows["clinical_context"]
    handler = service.registry.agents[AgentName.CONTEXT]
    if scenario == "denied_tool":

        async def denied(task, access):
            await access.call(ToolName.MCP_EVIDENCE)
            raise AssertionError("denied call must not return")

        service.registry.agents[AgentName.CONTEXT] = denied
    elif scenario == "budget":
        service.registry.workflows["clinical_context"] = replace(
            definition, policy=definition.policy.model_copy(update={"max_steps": 2})
        )
    elif scenario == "timeout":

        async def slow(task, access):
            await asyncio.sleep(1)
            raise AssertionError("late agent result must not publish")

        service.registry.agents[AgentName.CONTEXT] = slow
        service.registry.workflows["clinical_context"] = replace(
            definition, policy=definition.policy.model_copy(update={"step_timeout_seconds": 0.02})
        )
    else:

        async def wrong_trace(task, access):
            result = await handler(task, access)
            return result.model_copy(
                update={
                    "agent_output": result.agent_output.model_copy(update={"trace_id": uuid4()})
                }
            )

        service.registry.agents[AgentName.CONTEXT] = wrong_trace
    pending = create(service, context.patient_id, "clinical_context")
    state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert state.status == "FAILED"
    assert (
        state.error_code
        == {
            "denied_tool": "tool_denied",
            "budget": "step_budget_exhausted",
            "timeout": "step_timeout",
            "wrong_trace": "agent_result_scope_violation",
        }[scenario]
    )
    assert not service.store.artifacts(context.patient_id, state.context.workflow_id)
    traces = service.store.traces(context.patient_id, state.context.workflow_id)
    assert not any(event.event == "retry" for event in traces)
    if scenario == "denied_tool":
        assert state.tool_calls == 0 and not any(
            event.event == "mcp_server_call" for event in traces
        )


@pytest.mark.anyio
async def test_cancelled_agent_cannot_publish_late_output(mcp_server):
    _, service, context, _, _ = mcp_server
    entered = asyncio.Event()

    async def wait(task, access):
        entered.set()
        await asyncio.sleep(2)
        raise HarnessError("execution_failed")

    service.registry.agents[AgentName.CONTEXT] = wait
    pending = create(service, context.patient_id, "clinical_context")
    running = asyncio.create_task(
        service.harness.execute(context.patient_id, pending.context.workflow_id)
    )
    await asyncio.wait_for(entered.wait(), timeout=2)
    service.harness.cancel(context.patient_id, pending.context.workflow_id)
    state = await running
    assert state.status == "CANCELLED"
    assert not service.store.artifacts(context.patient_id, pending.context.workflow_id)


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["unavailable", "missing_key"])
async def test_a2a_delegation_unavailable_persists_failure_before_any_mcp_read(mcp_server, mode):
    from mage_med_agent_harness.a2a_protocol import DelegationSigner

    _, service, context, _, _ = mcp_server
    if mode == "missing_key":
        service.a2a_client.signer = DelegationSigner(None)
    else:
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        service.a2a_client.origin = f"http://127.0.0.1:{port}"
    pending = create(service, context.patient_id, "medical_evidence")
    state = await service.harness.execute(context.patient_id, pending.context.workflow_id)
    assert state.status == "FAILED" and state.error_code == "a2a_unavailable"
    assert state.tool_calls == 0
    assert not service.store.artifacts(context.patient_id, state.context.workflow_id)
    traces = service.store.traces(context.patient_id, state.context.workflow_id)
    assert any(event.event == "a2a_failed" for event in traces)
    assert not any(event.event == "mcp_server_call" for event in traces)
