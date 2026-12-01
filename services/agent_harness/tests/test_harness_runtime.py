"""Isolated execution tests. Unit agents are explicitly not deployed clinical agents."""

import asyncio
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path
from uuid import uuid4

import pytest
from mage_med_agent_harness.engine import AgentHarness
from mage_med_agent_harness.registry import Registry, WorkflowDefinition, WorkflowStep
from mage_med_agent_harness.state import (
    TRANSITIONS,
    HarnessError,
    RetryableFailure,
    check_transition,
)
from mage_med_contracts.harness import (
    AgentName,
    AgentResult,
    ExecutionPolicy,
    ExecutionTrace,
    ReviewDecision,
    StepArtifact,
    ToolName,
    ToolPermission,
    WorkflowContext,
    WorkflowState,
    WorkflowView,
)
from mage_med_contracts.harness import (
    ExecutionStatus as S,
)
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationOptions,
    VerificationRequest,
)
from mage_med_evaluation.runner import load_suite
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[3]
_, CATALOG, CASES = load_suite(ROOT / "data/synthetic/evidence_verification/v1")
CASE = CASES.cases[0]
SOURCE = next(
    item for item in CATALOG.sources if item.evidence_id == CASE.request.evidence[0].evidence_id
)
PACKET = StepArtifact(evidence=[SOURCE], claims=CASE.request.claims)


class MemoryStore:
    """Isolated store double; SQLite acceptance has separate application tests."""

    def __init__(self):
        self.state = None
        self.events, self.outputs = [], []
        self.report = self.review = None

    def create(self, state):
        self.state = state
        self.events.append(
            ExecutionTrace(
                workflow_id=state.context.workflow_id,
                trace_id=state.context.trace_id,
                sequence=1,
                timestamp=state.created_at,
                event="created",
                state=state.status,
            )
        )
        return state

    def get(self, patient_id, workflow_id):
        if (
            self.state.context.patient_id != patient_id
            or self.state.context.workflow_id != workflow_id
        ):
            raise HarnessError("workflow_not_found")
        return self.state.model_copy(deep=True)

    def commit(self, state, trace, *, artifact=None, report=None, review=None):
        if state.revision != self.state.revision + 1:
            raise HarnessError("checkpoint_conflict")
        check_transition(self.state.status, state.status)
        self.state = state.model_copy(deep=True)
        self.events.append(trace)
        if artifact is not None:
            self.outputs.append(artifact)
        if report is not None:
            self.report = report
        if review is not None:
            self.review = review
        return state

    def artifacts(self, patient_id, workflow_id):
        self.get(patient_id, workflow_id)
        return list(self.outputs)

    def view(self, patient_id, workflow_id):
        return WorkflowView(
            state=self.get(patient_id, workflow_id), verification=self.report, review=self.review
        )

    def traces(self, patient_id, workflow_id):
        self.get(patient_id, workflow_id)
        return list(self.events)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def make_runtime(
    *,
    handler=None,
    agent=None,
    checkpoint=None,
    permissions=True,
    policy=None,
    two_steps=False,
    two_agents=False,
):
    registry, store = Registry(), MemoryStore()

    async def unit_read(context):
        return PACKET

    async def empty_read(context):
        return StepArtifact()

    async def verify(context, artifacts):
        evidence = {item.evidence_id: item for artifact in artifacts for item in artifact.evidence}
        return EvidenceVerifier().verify(
            context.patient_id,
            VerificationRequest(
                options=VerificationOptions(as_of=context.as_of),
                evidence=[EvidenceReference.from_evidence(item) for item in evidence.values()],
                claims=[claim for artifact in artifacts for claim in artifact.claims],
            ),
            CatalogResolver(CATALOG.sources),
        )

    registry.register_tool(ToolName.STRUCTURED, handler or unit_read)
    registry.register_tool(ToolName.TEXT, empty_read)
    if agent:
        registry.register_agent(AgentName.STRUCTURED, agent)
    steps = (
        [WorkflowStep("unit-agent", agent=AgentName.STRUCTURED)]
        if agent
        else [WorkflowStep("unit-read", tool=ToolName.STRUCTURED)]
    )
    if two_steps:
        steps.append(WorkflowStep("unit-second-read", tool=ToolName.TEXT))
    if two_agents:
        steps.append(WorkflowStep("unit-second-agent", agent=AgentName.STRUCTURED))
    grants = (
        (
            ToolPermission(tool=ToolName.STRUCTURED, agent=AgentName.STRUCTURED if agent else None),
            ToolPermission(tool=ToolName.TEXT),
        )
        if permissions
        else ()
    )
    definition = WorkflowDefinition(
        "unit-test", "1.0.0", tuple(steps), grants, policy or ExecutionPolicy()
    )
    registry.register_workflow(definition)
    now = datetime.now(UTC)
    state = store.create(
        WorkflowState(
            context=WorkflowContext(
                workflow_id=uuid4(),
                patient_id=CASE.patient_id,
                trace_id=uuid4(),
                actor_id="unit-only",
                synthetic=True,
                as_of=CASE.request.options.as_of,
                source_snapshot_sha256="0" * 64,
            ),
            workflow_name=definition.name,
            workflow_version=definition.version,
            definition_sha256=definition.fingerprint(),
            policy=definition.policy,
            idempotency_key=uuid4(),
            request_sha256="0" * 64,
            created_at=now,
            updated_at=now,
        )
    )
    harness = AgentHarness(registry, store, checkpoint or verify)
    return harness, store, state.context


@pytest.mark.parametrize(("before", "after"), list(product(S, S)))
def test_every_state_transition(before, after):
    if before == after or after in TRANSITIONS[before]:
        check_transition(before, after)
    else:
        with pytest.raises(HarnessError, match="invalid_transition"):
            check_transition(before, after)


@pytest.mark.anyio
async def test_two_steps_verify_each_and_pause_with_trace_then_authenticated_adapter_review():
    harness, store, context = make_runtime(two_steps=True)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.AWAITING_REVIEW and state.next_step == 2
    assert state.steps_used == 4 and state.tool_calls == 2 and len(store.outputs) == 2
    assert sum(event.state == S.VERIFYING for event in store.events) == 2
    assert [e.sequence for e in store.events] == list(range(1, state.revision + 2))
    assert all(e.trace_id == context.trace_id for e in store.events)
    assert "SYNTHETIC" not in "".join(e.model_dump_json() for e in store.events)
    assert store.report.factual_entailment == "requires_human_review"
    assert await harness.execute(context.patient_id, context.workflow_id) == state
    before = len(store.events)
    decision = ReviewDecision(review_id=store.review.review_id, decision="accept")
    reviewed = await harness.review(
        context.patient_id, context.workflow_id, decision, actor_id="unit-authenticated-reviewer"
    )
    assert reviewed.status == S.COMPLETED and store.review.status == "accepted"
    assert store.review.decided_by == "unit-authenticated-reviewer"
    assert store.outputs[0].review_status == "pending_clinician_review"
    assert (
        await harness.review(
            context.patient_id,
            context.workflow_id,
            decision,
            actor_id="unit-authenticated-reviewer",
        )
        == reviewed
    )
    assert len(store.events) == before + 1


@pytest.mark.anyio
async def test_denial_occurs_before_tool_access():
    calls = []

    async def forbidden(context):
        calls.append(context)
        return PACKET

    harness, store, context = make_runtime(handler=forbidden, permissions=False)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED and state.error_code == "tool_denied"
    assert not calls and state.tool_calls == 0
    assert any(event.event == "policy_denied" for event in store.events)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("policy", "expected", "calls"),
    [
        (ExecutionPolicy(max_tool_calls=0), "tool_budget_exhausted", 0),
        (ExecutionPolicy(max_steps=1), "step_budget_exhausted", 1),
        (ExecutionPolicy(max_steps=2), "step_budget_exhausted", 1),
    ],
)
async def test_budgets_fail_before_next_access(policy, expected, calls):
    harness, _, context = make_runtime(policy=policy, two_steps=True)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED and state.error_code == expected and state.tool_calls == calls


@pytest.mark.anyio
@pytest.mark.parametrize("exhaust", [False, True])
async def test_only_explicit_transient_failures_retry_with_consumed_budgets(exhaust):
    calls = 0

    async def flaky(context):
        nonlocal calls
        calls += 1
        if exhaust or calls == 1:
            raise RetryableFailure("PRIVATE clinical text must never enter trace")
        return PACKET

    harness, store, context = make_runtime(handler=flaky, policy=ExecutionPolicy(retry_limit=1))
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert calls == 2 and state.tool_calls == 2
    assert state.status == (S.FAILED if exhaust else S.AWAITING_REVIEW)
    if exhaust:
        assert state.error_code == "retry_exhausted"
    assert sum(e.event == "retry" for e in store.events) == 1
    assert "PRIVATE" not in state.model_dump_json() + "".join(
        e.model_dump_json() for e in store.events
    )


@pytest.mark.anyio
@pytest.mark.parametrize("whole_workflow", [False, True])
async def test_real_timeout_fails_without_mock_success(whole_workflow):
    async def slow(context):
        await asyncio.sleep(10)
        return PACKET

    policy = ExecutionPolicy(
        timeout_seconds=0.02 if whole_workflow else 2,
        step_timeout_seconds=1 if whole_workflow else 0.02,
        retry_limit=0,
    )
    harness, store, context = make_runtime(handler=slow, policy=policy)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED
    assert state.error_code == ("workflow_timeout" if whole_workflow else "step_timeout")
    assert not store.outputs and store.review is None


@pytest.mark.anyio
async def test_late_result_from_cancellation_suppressing_adapter_is_discarded():
    finished = asyncio.Event()

    async def stubborn(context):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            await asyncio.sleep(0.02)
            finished.set()
            return PACKET

    harness, store, context = make_runtime(
        handler=stubborn, policy=ExecutionPolicy(step_timeout_seconds=0.01, retry_limit=0)
    )
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED and state.error_code == "step_timeout"
    await asyncio.wait_for(finished.wait(), 1)
    assert not store.outputs and store.state == state


@pytest.mark.anyio
@pytest.mark.parametrize("at", [S.PENDING, S.RUNNING, S.VERIFYING, S.AWAITING_REVIEW])
async def test_cancellation_from_every_nonterminal_execution_phase(at):
    entered = asyncio.Event()

    async def slow(context):
        if at == S.RUNNING:
            entered.set()
            await asyncio.sleep(10)
        return PACKET

    async def pause_verification(context, artifacts):
        entered.set()
        await asyncio.sleep(10)

    harness, _store, context = make_runtime(
        handler=slow, checkpoint=pause_verification if at == S.VERIFYING else None
    )
    task = None
    if at in {S.RUNNING, S.VERIFYING}:
        task = asyncio.create_task(harness.execute(context.patient_id, context.workflow_id))
        await asyncio.wait_for(entered.wait(), 2)
    elif at == S.AWAITING_REVIEW:
        await harness.execute(context.patient_id, context.workflow_id)
    state = harness.cancel(context.patient_id, context.workflow_id)
    assert state.status == S.CANCELLED
    if task:
        assert (await task).status == S.CANCELLED
    assert harness.cancel(context.patient_id, context.workflow_id) == state
    assert await harness.execute(context.patient_id, context.workflow_id) == state


@pytest.mark.anyio
async def test_verification_rejects_invented_quote():
    async def unsupported(context):
        return PACKET.model_copy(
            update={
                "claims": [
                    PACKET.claims[0].model_copy(
                        update={"text": "A fabricated value not in this note"}
                    )
                ]
            }
        )

    harness, store, context = make_runtime(handler=unsupported)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED and state.error_code == "evidence_verification_failed"
    assert store.report.reference_integrity == "failed" and store.review is None


@pytest.mark.anyio
async def test_cross_patient_tool_output_never_persisted():
    async def foreign(context):
        return PACKET.model_copy(
            update={"evidence": [SOURCE.model_copy(update={"patient_id": uuid4()})]}
        )

    harness, store, context = make_runtime(handler=foreign)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.error_code == "patient_scope_violation" and not store.outputs
    with pytest.raises(HarnessError, match="workflow_not_found"):
        await harness.execute(uuid4(), context.workflow_id)


@pytest.mark.anyio
async def test_agent_registration_scope_tokens_and_expiring_capability():
    access_saved = []

    async def unit_agent(task, access):
        access_saved.append(access)
        assert task.remaining_tokens == 10 and not hasattr(task, "actor_id")
        packet = await access.call(ToolName.STRUCTURED)
        return AgentResult(
            **packet.model_dump(exclude={"tokens_used"}),
            tokens_used=3,
            task_id=task.task_id,
            workflow_id=task.workflow_id,
            patient_id=task.patient_id,
            agent=task.agent,
        )

    harness, _store, context = make_runtime(agent=unit_agent, policy=ExecutionPolicy(max_tokens=10))
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.AWAITING_REVIEW and state.tokens_used == 3 and state.tool_calls == 1
    with pytest.raises(HarnessError, match="capability_expired"):
        await access_saved[0].call(ToolName.STRUCTURED)
    assert len(harness.registry.agents) == 1


@pytest.mark.anyio
@pytest.mark.parametrize(
    "scenario", ["scope", "tool", "tokens", "no_tokens", "identity", "call_limit"]
)
async def test_agent_cannot_expand_scope_or_budgets(scenario):
    async def unit_agent(task, access):
        if scenario == "scope":
            await access.call(ToolName.STRUCTURED, patient_id=uuid4())
        elif scenario == "tool":
            try:
                await access.call("prescribe_medication")
            except HarnessError:
                pass  # Even a swallowed denial must leave the workflow failed.
        elif scenario == "call_limit":
            for _ in range(5):
                await access.call(ToolName.STRUCTURED)
        return AgentResult(
            **PACKET.model_dump(exclude={"tokens_used"}),
            tokens_used=11 if scenario == "tokens" else 0,
            task_id=uuid4() if scenario == "identity" else task.task_id,
            workflow_id=task.workflow_id,
            patient_id=task.patient_id,
            agent=task.agent,
        )

    harness, store, context = make_runtime(
        agent=unit_agent, policy=ExecutionPolicy(max_tokens=0 if scenario == "no_tokens" else 10)
    )
    state = await harness.execute(context.patient_id, context.workflow_id)
    expected = {
        "scope": "patient_scope_violation",
        "tool": "tool_denied",
        "tokens": "token_budget_exhausted",
        "no_tokens": "token_budget_exhausted",
        "identity": "agent_result_scope_violation",
        "call_limit": "permission_budget_exhausted",
    }
    assert state.status == S.FAILED and state.error_code == expected[scenario]
    assert store.review is None


@pytest.mark.anyio
async def test_empty_data_abstains_and_nontransient_error_is_not_retried():
    async def empty(context):
        return StepArtifact()

    harness, store, context = make_runtime(handler=empty)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.error_code == "insufficient_evidence" and store.review is None

    async def broken(context):
        raise ValueError("PRIVATE clinical text")

    harness, store, context = make_runtime(handler=broken)
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.error_code == "execution_failed" and state.tool_calls == 1
    assert "PRIVATE" not in state.model_dump_json()


@pytest.mark.anyio
async def test_review_rejection_and_forbidden_decisions():
    harness, store, context = make_runtime()
    await harness.execute(context.patient_id, context.workflow_id)
    with pytest.raises(HarnessError, match="review_not_found"):
        await harness.review(
            context.patient_id,
            context.workflow_id,
            ReviewDecision(review_id=uuid4(), decision="accept"),
            actor_id="unit-reviewer",
        )
    rejected = await harness.review(
        context.patient_id,
        context.workflow_id,
        ReviewDecision(review_id=store.review.review_id, decision="reject"),
        actor_id="unit-reviewer",
    )
    assert rejected.status == S.FAILED and rejected.error_code == "review_rejected"
    with pytest.raises(HarnessError, match="invalid_transition"):
        await harness.review(
            context.patient_id,
            context.workflow_id,
            ReviewDecision(review_id=store.review.review_id, decision="accept"),
            actor_id="unit-reviewer",
        )


@pytest.mark.anyio
async def test_crashed_execution_is_not_replayed_after_deadline():
    harness, store, context = make_runtime()
    store.state = store.state.model_copy(
        update={"status": S.RUNNING, "deadline_at": datetime.now(UTC) - timedelta(seconds=1)}
    )
    state = await harness.execute(context.patient_id, context.workflow_id)
    assert state.status == S.FAILED and state.error_code == "interrupted_execution"
    assert state.tool_calls == 0


def test_registration_and_contracts_fail_closed():
    registry = Registry()
    with pytest.raises(ValueError):
        registry.register_tool("order_medication", lambda context: None)
    with pytest.raises(ValueError):
        registry.register_agent("autonomous_doctor", lambda task, access: None)
    with pytest.raises(ValidationError):
        ToolPermission(tool=ToolName.STRUCTURED, operation="write")
    with pytest.raises(ValidationError):
        ToolPermission(tool=ToolName.STRUCTURED, agent=AgentName.EVIDENCE)
    with pytest.raises(ValidationError):
        StepArtifact(model_generated=True, assertion_class="extracted")
    with pytest.raises(ValidationError):
        WorkflowContext(
            workflow_id=uuid4(),
            patient_id=uuid4(),
            trace_id=uuid4(),
            actor_id="unit",
            purpose="prescribing",
            synthetic=True,
            as_of=datetime.now(UTC),
            source_snapshot_sha256="0" * 64,
        )


@pytest.mark.anyio
async def test_caller_cancellation_persists_cancelled_state_and_blocks_late_completion():
    entered = asyncio.Event()

    async def slow(context):
        entered.set()
        await asyncio.sleep(10)
        return PACKET

    harness, store, context = make_runtime(handler=slow)
    task = asyncio.create_task(harness.execute(context.patient_id, context.workflow_id))
    await asyncio.wait_for(entered.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert store.state.status == S.CANCELLED and not store.outputs


@pytest.mark.anyio
async def test_shutdown_cancels_running_workflows_and_duplicate_execution_is_denied():
    entered = asyncio.Event()

    async def slow(context):
        entered.set()
        await asyncio.sleep(10)
        return PACKET

    harness, store, context = make_runtime(handler=slow)
    task = asyncio.create_task(harness.execute(context.patient_id, context.workflow_id))
    await asyncio.wait_for(entered.wait(), 2)
    with pytest.raises(HarnessError, match="execution_already_running"):
        await harness.execute(context.patient_id, context.workflow_id)
    await harness.close()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert store.state.status == S.CANCELLED


@pytest.mark.anyio
async def test_review_check_timeout_fails_and_discards_late_verifier_result():
    harness, store, context = make_runtime(policy=ExecutionPolicy(step_timeout_seconds=0.05))
    await harness.execute(context.patient_id, context.workflow_id)
    assert store.state.status == S.AWAITING_REVIEW
    report = store.report
    finished = asyncio.Event()

    async def stubborn(context, artifacts):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            await asyncio.sleep(0.01)
            finished.set()
            return report

    harness.checkpoint = stubborn
    result = await harness.review(
        context.patient_id,
        context.workflow_id,
        ReviewDecision(review_id=store.review.review_id, decision="accept"),
        actor_id="unit-reviewer",
    )
    assert result.status == S.FAILED and result.error_code == "review_source_unavailable"
    await asyncio.wait_for(finished.wait(), 1)
    assert store.state == result and store.review.status == "pending"


@pytest.mark.anyio
async def test_changed_definition_with_same_version_is_not_executed():
    from dataclasses import replace

    harness, store, context = make_runtime()
    original = harness.registry.workflows[store.state.workflow_name]
    harness.registry.workflows[original.name] = replace(original, permissions=())
    with pytest.raises(HarnessError, match="workflow_version_unavailable"):
        await harness.execute(context.patient_id, context.workflow_id)
    assert store.state.status == S.PENDING and store.state.tool_calls == 0


@pytest.mark.anyio
async def test_verified_checkpoint_cannot_switch_patient_scope():
    harness, store, context = make_runtime()
    original = harness.checkpoint

    async def wrong(context, artifacts):
        report = await original(context, artifacts)
        return report.model_copy(update={"patient_id": uuid4()})

    harness.checkpoint = wrong
    result = await harness.execute(context.patient_id, context.workflow_id)
    assert result.status == S.FAILED and result.error_code == "patient_scope_violation"
    assert store.report is None and store.review is None


@pytest.mark.anyio
async def test_unknown_token_usage_retains_reservation_and_blocks_unsafe_retry():
    allowances = []

    async def unit_agent(task, access):
        allowances.append(task.remaining_tokens)
        raise RetryableFailure("explicit isolated unknown inference outcome")

    harness, store, context = make_runtime(
        agent=unit_agent, policy=ExecutionPolicy(max_tokens=4, retry_limit=2)
    )
    result = await harness.execute(context.patient_id, context.workflow_id)
    assert result.status == S.FAILED and result.error_code == "token_budget_exhausted"
    assert allowances == [4] and result.tokens_used == 0 and result.tokens_reserved == 4
    assert result.token_usage_status == "incomplete" and not store.outputs


@pytest.mark.anyio
async def test_successful_token_accounting_releases_unused_allowance_between_agents():
    allowances = []

    async def unit_agent(task, access):
        allowances.append(task.remaining_tokens)
        packet = PACKET.model_copy(
            update={"claims": [PACKET.claims[0].model_copy(update={"claim_id": task.step_id})]}
        )
        return AgentResult(
            **packet.model_dump(exclude={"tokens_used"}),
            tokens_used=2,
            task_id=task.task_id,
            workflow_id=task.workflow_id,
            patient_id=task.patient_id,
            agent=task.agent,
        )

    harness, _store, context = make_runtime(
        agent=unit_agent, two_agents=True, policy=ExecutionPolicy(max_tokens=12)
    )
    result = await harness.execute(context.patient_id, context.workflow_id)
    assert result.status == S.AWAITING_REVIEW and allowances == [6, 10]
    assert result.tokens_used == result.tokens_reserved == 4
    assert result.token_usage_status == "complete"
