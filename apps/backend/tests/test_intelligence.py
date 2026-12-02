"""Main workflow gates. Unit providers are explicit; the final gate uses real services."""

import asyncio
import json
import os
import socket
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from embedding_helpers import UnitProvider
from generation_helpers import UnitLLM
from httpx2 import AsyncClient
from mage_med_agent_harness.registry import WorkflowOperation
from mage_med_contracts.agents import AgentInput, AgentName
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_contracts.harness import CreateWorkflowRequest, OperationName, ReviewDecision
from mage_med_contracts.intelligence import ClinicalReviewPacket
from mage_med_generation.provider import GenerationResult
from mage_med_retrieval.index import FaissArtifacts
from pydantic import ValidationError
from retrieval_helpers import UnitGraph
from test_mcp_protocol import API_TOKEN
from test_mcp_protocol import mcp_server as _protocol_fixture

mcp_server = _protocol_fixture
QUESTION = "Summarize 4548-4 HbA1c and penicillin history from the supplied records."


class WorkflowUnitLLM(UnitLLM):
    """Explicit test-only output and token counts, never a live inference claim."""

    async def generate(self, request):
        result = await super().generate(request)
        if getattr(self, "missing_usage", False):
            return result
        return GenerationResult(
            result.output,
            result.model_info,
            result.metrics.model_copy(update={"prompt_tokens": 100, "completion_tokens": 20}),
        )


def pending(service, patient, *, as_of=None):
    return service.create(
        patient,
        CreateWorkflowRequest(
            workflow_name="clinical_intelligence",
            clinician_question=QUESTION,
            idempotency_key=uuid4(),
            as_of=as_of or datetime(2026, 11, 27, tzinfo=UTC),
        ),
        actor_id="synthetic-workflow-reviewer",
    )


def unit_dependencies(app, service, patient, tmp_path):
    app.state.retrieval_service.graph = UnitGraph(service.engine)
    embedding = app.state.embedding_service
    embedding.provider = UnitProvider()
    embedding.artifacts = FaissArtifacts(tmp_path / "unit-indexes", cpu_threads=1)
    embedding.build(EmbeddingScope(kind="patient", patient_id=patient))
    llm = WorkflowUnitLLM()
    app.state.clinical_synthesis_service.provider = llm
    return llm


def assert_packet(service, state):
    assert state.status == "AWAITING_REVIEW", state.error_code
    assert (state.steps_used, state.tool_calls, state.next_step) == (18, 7, 6)
    assert state.tokens_used > 0 and state.tokens_reserved == state.tokens_used
    assert state.token_usage_status == "complete"
    view = service.store.view(state.context.patient_id, state.context.workflow_id)
    packet = view.review_packet
    assert packet is not None and packet.synthetic and packet.review_required
    assert packet.review_status == "pending_clinician_review" and view.review.status == "pending"
    assert packet.verification.report_id == view.review.report_id == view.verification.report_id
    assert packet.verification.reference_integrity == "passed"
    assert packet.verification.factual_entailment == "requires_human_review"
    assert packet.human_review_claim_ids and packet.missing_information
    assert packet.generation.context_origin == "authorized_workflow_artifacts"
    assert packet.generation.metrics.attempts == 1
    assert packet.generation.synthesis.supporting_evidence_ids
    ids = {item.evidence_id for item in packet.evidence}
    assert set(packet.generation.synthesis.supporting_evidence_ids) <= ids
    assert all(
        item.patient_id == state.context.patient_id and item.source.source_locator
        for item in packet.evidence
    )
    artifacts = service.store.artifacts(state.context.patient_id, state.context.workflow_id)
    assert [a.agent_output.agent for a in artifacts if a.agent_output] == list(AgentName)
    assert len(service.registry.agents) == 3
    traces = service.store.traces(state.context.patient_id, state.context.workflow_id)
    assert all(event.trace_id == state.context.trace_id for event in traces)
    assert sum(event.event == "mcp_server_call" for event in traces) == 6
    assert sum(event.event == "operation_finished" for event in traces) == 2
    assert any(event.event == "a2a_completed" for event in traces)
    assert [event.sequence for event in traces] == list(range(1, len(traces) + 1))
    text = json.dumps([event.model_dump(mode="json") for event in traces])
    assert QUESTION not in text and str(state.context.patient_id) not in text
    return packet, traces


@pytest.mark.anyio
async def test_full_workflow_unit_inference_real_mcp_a2a_persistence_review_and_idempotency(
    mcp_server, tmp_path
):
    app, service, context, _, base = mcp_server
    llm = unit_dependencies(app, service, context.patient_id, tmp_path)
    before = service.sources.snapshot(context.patient_id).fingerprint
    start = pending(service, context.patient_id)
    state = await service.harness.execute(context.patient_id, start.context.workflow_id)
    packet, _ = assert_packet(service, state)
    assert llm.calls == 1 and state.tokens_used == 120
    assert llm.last_request.max_attempts == 1
    replay = await service.harness.execute(context.patient_id, state.context.workflow_id)
    assert replay == state and llm.calls == 1
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    path = f"/api/v1/patients/{context.patient_id}/workflows/{state.context.workflow_id}"
    async with AsyncClient(base_url=base, trust_env=False) as client:
        response = await client.get(path, headers=headers)
        assert response.status_code == 200 and response.json()["review_packet"][
            "workflow_id"
        ] == str(state.context.workflow_id)
        assert (await client.get(path)).status_code == 401
        assert (
            await client.get(path, headers={**headers, "X-Patient-Scope": str(uuid4())})
        ).status_code == 403
    view = service.store.view(context.patient_id, state.context.workflow_id)
    accepted = await service.harness.review(
        context.patient_id,
        state.context.workflow_id,
        ReviewDecision(review_id=view.review.review_id, decision="accept"),
        actor_id="synthetic-reviewer",
    )
    assert accepted.status == "COMPLETED"
    assert (
        service.store.view(context.patient_id, state.context.workflow_id).review.scope
        == "research_packet_only_no_clinical_record_promotion"
    )
    assert service.sources.snapshot(context.patient_id).fingerprint == before
    assert packet.model_generated
    for changed in (
        {"patient_id": str(uuid4())},
        {"synthetic": False},
        {"unsupported_claim_ids": ["fabricated-claim"]},
    ):
        with pytest.raises(ValidationError):
            ClinicalReviewPacket.model_validate({**packet.model_dump(mode="json"), **changed})


@pytest.mark.anyio
@pytest.mark.parametrize(
    "scenario",
    [
        "llm_unavailable",
        "invalid_citation",
        "invalid_output",
        "missing_usage",
        "token_budget",
        "source_changed",
        "a2a_unavailable",
        "mcp_unavailable",
        "empty_graph",
        "graph_unavailable",
        "empty_vector",
        "no_evidence",
        "timeout",
        "cancel",
    ],
)
async def test_workflow_fails_closed_without_review_packet(mcp_server, tmp_path, scenario):
    app, service, context, _, _ = mcp_server
    llm = unit_dependencies(app, service, context.patient_id, tmp_path)
    definition = service.registry.workflows["clinical_intelligence"]
    before = service.sources.snapshot(context.patient_id).fingerprint
    if scenario == "llm_unavailable":
        llm.unavailable = True
    elif scenario == "invalid_citation":
        llm.mutate = lambda payload: payload["patient_summary"][0].update(evidence_id=str(uuid4()))
    elif scenario == "invalid_output":
        llm.mutate = lambda payload: payload.update(review_required=False)
    elif scenario == "missing_usage":
        llm.missing_usage = True
    elif scenario == "token_budget":
        service.registry.workflows[definition.name] = replace(
            definition, policy=definition.policy.model_copy(update={"max_tokens": 100})
        )
    elif scenario == "source_changed":
        from mage_med_backend.persistence.models import ObservationRecord
        from sqlalchemy import select
        from sqlalchemy.orm import Session

        def change_source():
            with Session(service.engine) as session, session.begin():
                row = session.scalars(select(ObservationRecord)).first()
                row.status = "amended"

        llm.after_generate = change_source
    elif scenario == "a2a_unavailable":
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        service.a2a_client.origin = f"http://127.0.0.1:{port}"
    elif scenario == "mcp_unavailable":
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        service.mcp_client.endpoint = f"http://127.0.0.1:{port}/mcp"
    elif scenario == "empty_graph":
        app.state.retrieval_service.graph.expand_retrieval = lambda *_args, **_kwargs: []
    elif scenario == "graph_unavailable":
        app.state.retrieval_service.graph.unavailable = True
    elif scenario == "empty_vector":
        original_search = app.state.embedding_service.search

        def empty_vector(*args, **kwargs):
            return original_search(*args, **kwargs).model_copy(update={"matches": []})

        app.state.embedding_service.search = empty_vector
    elif scenario == "no_evidence":
        original = service.registry.agents[AgentName.MEDICAL_EVIDENCE]

        async def empty(task, access):
            result = await original(task, access)
            return result.model_copy(
                update={
                    "evidence": [],
                    "claims": [],
                    "agent_output": result.agent_output.model_copy(
                        update={
                            "evidence_ids": [],
                            "claim_ids": [],
                            "supporting": [],
                            "potentially_contradictory": [],
                            "unassessed": [],
                            "status": "abstained",
                        }
                    ),
                }
            )

        service.registry.agents[AgentName.MEDICAL_EVIDENCE] = empty
    entered = asyncio.Event()
    if scenario in {"timeout", "cancel"}:

        async def slow(_context, _budget):
            entered.set()
            await asyncio.sleep(30)
            raise AssertionError("late result must not publish")

        service.registry.operations[OperationName.SYNTHESIZE] = WorkflowOperation(
            slow, uses_model=True
        )
        if scenario == "timeout":
            service.registry.workflows[definition.name] = replace(
                definition, policy=definition.policy.model_copy(update={"step_timeout_seconds": 10})
            )
    start = pending(service, context.patient_id)
    execution = asyncio.create_task(
        service.harness.execute(context.patient_id, start.context.workflow_id)
    )
    if scenario == "cancel":
        await asyncio.wait_for(entered.wait(), timeout=60)
        service.harness.cancel(context.patient_id, start.context.workflow_id)
    state = await execution
    assert state.status == ("CANCELLED" if scenario == "cancel" else "FAILED")
    expected = {
        "llm_unavailable": "llm_unavailable",
        "invalid_citation": "llm_invalid_citations",
        "invalid_output": "llm_output_invalid",
        "missing_usage": "llm_usage_unavailable",
        "token_budget": "token_budget_exhausted",
        "source_changed": "sources_changed",
        "a2a_unavailable": "a2a_unavailable",
        "mcp_unavailable": "mcp_unavailable",
        "empty_graph": "empty_patient_graph",
        "graph_unavailable": "mcp_source_unavailable",
        "empty_vector": "no_vector_evidence",
        "no_evidence": "no_retrieved_evidence",
        "timeout": "step_timeout",
        "cancel": "execution_cancelled",
    }
    assert state.error_code == expected[scenario]
    view = service.store.view(context.patient_id, state.context.workflow_id)
    assert view.review is None and view.review_packet is None
    assert llm.calls == (
        1
        if scenario
        in {
            "llm_unavailable",
            "invalid_citation",
            "invalid_output",
            "missing_usage",
            "source_changed",
        }
        else 0
    )
    if scenario in {
        "llm_unavailable",
        "invalid_citation",
        "invalid_output",
        "missing_usage",
        "source_changed",
        "timeout",
        "cancel",
        "token_budget",
    }:
        assert state.tokens_reserved > 0 and state.token_usage_status == "incomplete"
    if scenario != "source_changed":
        assert service.sources.snapshot(context.patient_id).fingerprint == before


@pytest.mark.anyio
async def test_missing_notes_preserves_missingness_and_stops_before_delegation(mcp_server):
    from mage_med_backend.persistence.models import ClinicalNoteRecord
    from sqlalchemy import update
    from sqlalchemy.orm import Session

    _, service, context, _, _ = mcp_server
    # Make every note explicitly future-dated in this isolated synthetic database.
    with Session(service.engine) as session, session.begin():
        session.execute(
            update(ClinicalNoteRecord).values(authored_at=datetime(2027, 1, 1, tzinfo=UTC))
        )
    start = pending(service, context.patient_id, as_of=datetime(2026, 1, 15, 9, tzinfo=UTC))
    state = await service.harness.execute(context.patient_id, start.context.workflow_id)
    assert state.status == "FAILED" and state.error_code == "missing_notes"
    artifacts = service.store.artifacts(context.patient_id, state.context.workflow_id)
    assert artifacts[0].agent_output.missing_information
    assert not any(
        event.event == "a2a_submitted"
        for event in service.store.traces(context.patient_id, state.context.workflow_id)
    )


@pytest.mark.anyio
async def test_workflow_input_auth_scope_and_missing_patient(mcp_server):
    _, _, context, _, base = mcp_server
    body = {
        "workflow_name": "clinical_intelligence",
        "clinician_question": QUESTION,
        "idempotency_key": str(uuid4()),
        "as_of": "2026-11-27T00:00:00Z",
    }
    request = CreateWorkflowRequest.model_validate(body)
    assert CreateWorkflowRequest.model_validate(request.model_dump()) == request
    for changes in (
        {"clinician_question": " "},
        {"clinician_question": None},
        {"agent_input": AgentInput(query="forged").model_dump()},
        {"actor_id": "administrator"},
    ):
        with pytest.raises(ValidationError):
            CreateWorkflowRequest.model_validate({**body, **changes})
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    path = f"/api/v1/patients/{context.patient_id}/workflows"
    async with AsyncClient(base_url=base, trust_env=False) as client:
        assert (await client.post(path, json=body)).status_code == 401
        assert (
            await client.post(path, json=body, headers={"Authorization": headers["Authorization"]})
        ).status_code == 403
        patient = uuid4()
        response = await client.post(
            f"/api/v1/patients/{patient}/workflows",
            json=body,
            headers={**headers, "X-Patient-Scope": str(patient)},
        )
        assert response.status_code == 404


@pytest.mark.anyio
async def test_nonblocking_start_status_result_and_repeated_start_do_not_repeat_inference(
    mcp_server, tmp_path
):
    app, service, context, _, base = mcp_server
    llm = unit_dependencies(app, service, context.patient_id, tmp_path)
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(context.patient_id)}
    path = f"/api/v1/patients/{context.patient_id}/workflows"
    async with AsyncClient(base_url=base, headers=headers, trust_env=False) as client:
        created = await client.post(
            path,
            json={
                "workflow_name": "clinical_intelligence",
                "clinician_question": QUESTION,
                "idempotency_key": str(uuid4()),
                "as_of": "2026-11-27T00:00:00Z",
            },
        )
        assert created.status_code == 200
        path += "/" + created.json()["context"]["workflow_id"]
        assert (await client.get(path + "/result")).status_code == 409
        first = await client.post(path + "/start")
        assert first.status_code == 202 and first.json()["status"] == "RUNNING"
        repeated = await client.post(path + "/start")
        assert repeated.status_code == 202
        async with asyncio.timeout(60):
            while True:
                status = await client.get(path + "/status")
                assert status.status_code == 200
                if status.json()["status"] not in {"RUNNING", "VERIFYING"}:
                    break
                await asyncio.sleep(0.05)
        result = await client.get(path + "/result")
        assert result.status_code == 200
        assert result.json()["state"]["status"] == "AWAITING_REVIEW", result.text
        packet = ClinicalReviewPacket.model_validate(result.json()["review_packet"])
        assert packet.review_status == "pending_clinician_review"
        assert llm.calls == 1
        assert (await client.post(path + "/start")).json()["status"] == "AWAITING_REVIEW"
        assert llm.calls == 1


@pytest.mark.anyio
async def test_versioned_demo_case_import_replay_conflicts_and_missingness(mcp_server, tmp_path):
    from mage_med_backend.config import Settings

    from scripts.run_clinical_demo import import_sources, load_case

    app, service, _, _, _ = mcp_server
    case = load_case()
    import_sources(service.engine, Settings(), case)
    from uuid import UUID

    patient = UUID(case["patient_id"])
    llm = unit_dependencies(app, service, patient, tmp_path)
    start = pending(service, patient)
    state = await service.harness.execute(patient, start.context.workflow_id)
    packet, _ = assert_packet(service, state)
    warnings = {issue.code for issue in packet.verification_warnings}
    assert set(case["expected_warning_codes"]) <= warnings
    assert packet.missing_information and packet.human_review_claim_ids
    assert llm.calls == 1


@pytest.mark.anyio
@pytest.mark.neo4j_smoke
@pytest.mark.embedding_model
@pytest.mark.ollama_smoke
async def test_complete_synthetic_case_real_retrieval_mcp_a2a_llm_verification(
    mcp_server, tmp_path
):
    if any(
        os.getenv(key) != "1"
        for key in (
            "MAGE_MED_RUN_NEO4J_SMOKE",
            "MAGE_MED_RUN_EMBEDDING_MODEL",
            "MAGE_MED_RUN_OLLAMA_SMOKE",
        )
    ):
        pytest.skip("not run: requires real Neo4j, cached MiniLM, local Ollama and independent A2A")
    from mage_med_backend.graph_sync import GraphSyncService

    from scripts.run_clinical_demo import import_sources, load_case

    app, service, _, _, base = mcp_server
    from uuid import UUID

    from mage_med_backend.config import Settings

    case = load_case()
    import_sources(service.engine, Settings(), case)
    patient = UUID(case["patient_id"])
    status = await app.state.clinical_synthesis_service.provider.availability()
    assert status.status == "available", status.error_code
    GraphSyncService(service.engine, app.state.retrieval_service.graph).synchronize(
        patient_id=patient
    )
    app.state.embedding_service.build(EmbeddingScope(kind="patient", patient_id=patient))
    before = service.sources.snapshot(patient).fingerprint
    headers = {"Authorization": "Bearer " + API_TOKEN, "X-Patient-Scope": str(patient)}
    async with AsyncClient(base_url=base, trust_env=False, timeout=610) as client:
        path = f"/api/v1/patients/{patient}/workflows"
        created = await client.post(
            path,
            headers=headers,
            json={
                "workflow_name": "clinical_intelligence",
                "clinician_question": QUESTION,
                "idempotency_key": str(uuid4()),
                "as_of": "2026-11-27T00:00:00Z",
            },
        )
        assert created.status_code == 200
        workflow_id = created.json()["context"]["workflow_id"]
        started = await client.post(path + f"/{workflow_id}/start", headers=headers)
        assert started.status_code == 202
        async with asyncio.timeout(610):
            while True:
                executed = await client.get(path + f"/{workflow_id}/status", headers=headers)
                assert executed.status_code == 200
                if executed.json()["status"] not in {"PENDING", "RUNNING", "VERIFYING"}:
                    break
                await asyncio.sleep(0.1)
        from mage_med_contracts.harness import WorkflowState

        state = WorkflowState.model_validate(executed.json())
    packet, traces = assert_packet(service, state)
    assert packet.generation.model_info.provider == "ollama"
    assert any("vector" in item.retrieval_methods for item in packet.evidence)
    assert any(item.graph_relationships for item in packet.evidence)
    assert set(case["expected_warning_codes"]) <= {
        issue.code for issue in packet.verification_warnings
    }
    assert service.sources.snapshot(patient).fingerprint == before
    (tmp_path / "clinical-intelligence-live-report.json").write_text(
        json.dumps(
            {
                "status": "run",
                "synthetic": True,
                "state": state.status,
                "steps": state.steps_used,
                "tool_calls": state.tool_calls,
                "trace_events": len(traces),
                "model": packet.generation.model_info.model,
                "digest": packet.generation.model_info.digest,
                "metrics": packet.generation.metrics.model_dump(),
                "sources_unchanged": True,
                "reference_integrity": packet.verification.reference_integrity,
                "factual_entailment": packet.verification.factual_entailment,
                "review_status": packet.review_status,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
