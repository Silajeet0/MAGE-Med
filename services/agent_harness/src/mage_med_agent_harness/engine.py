"""Bounded cooperative execution, durable checkpoints and explicit human review."""

import asyncio
import hashlib
import json
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta
from time import perf_counter
from typing import Any, TypeVar
from uuid import UUID, uuid4, uuid5

from mage_med_contracts.agents import AgentInput, AgentName
from mage_med_contracts.harness import (
    AgentResult,
    AgentTask,
    ExecutionTrace,
    ReviewDecision,
    ReviewRequest,
    StepArtifact,
    ToolName,
    WorkflowContext,
    WorkflowState,
)
from mage_med_contracts.harness import (
    ExecutionStatus as S,
)
from mage_med_contracts.verification import VerificationReport

from mage_med_agent_harness.ports import Checkpoint, WorkflowStore
from mage_med_agent_harness.registry import Registry, WorkflowDefinition, WorkflowStep
from mage_med_agent_harness.state import HarnessError, RetryableFailure, check_transition

T = TypeVar("T")
NAMESPACE = UUID("ba26143a-0b89-44b5-a28f-fbc34c9af841")
TERMINAL = {S.COMPLETED, S.FAILED, S.CANCELLED}


def utc_now() -> datetime:
    return datetime.now(UTC)


def checksum(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        ).encode()
    ).hexdigest()


class _Access:
    """An expiring patient-bound capability, not an engine/database reference."""

    def __init__(
        self,
        harness: "AgentHarness",
        context: WorkflowContext,
        definition: WorkflowDefinition,
        step: WorkflowStep,
    ) -> None:
        self._harness, self._context = harness, context
        self._definition, self._step = definition, step
        self.active = True

    async def call(self, tool: ToolName, *, patient_id: UUID | None = None) -> StepArtifact:
        if not self.active:
            raise HarnessError("capability_expired")
        return await self._harness._tool(
            self._context,
            self._definition,
            self._step,
            tool,
            requested_patient=patient_id,
            capability=self,
        )


class AgentHarness:
    def __init__(self, registry: Registry, store: WorkflowStore, checkpoint: Checkpoint) -> None:
        self.registry, self.store, self.checkpoint = registry, store, checkpoint
        self._active: dict[UUID, asyncio.Task[Any]] = {}
        self._children: set[asyncio.Task[Any]] = set()
        self._background: set[asyncio.Task[WorkflowState]] = set()

    def _save(
        self,
        state: WorkflowState,
        event: str = "state_changed",
        *,
        artifact: StepArtifact | None = None,
        report: VerificationReport | None = None,
        review: ReviewRequest | None = None,
        trace_fields: dict[str, Any] | None = None,
        **changes: Any,
    ) -> WorkflowState:
        next_state = WorkflowState.model_validate(
            {
                **state.model_dump(),
                **changes,
                "revision": state.revision + 1,
                "updated_at": utc_now(),
            }
        )
        check_transition(state.status, next_state.status)
        trace = ExecutionTrace.model_validate(
            {
                "workflow_id": state.context.workflow_id,
                "trace_id": state.context.trace_id,
                "sequence": next_state.revision + 1,
                "timestamp": next_state.updated_at,
                "event": event,
                "state": next_state.status,
                **(trace_fields or {}),
            }
        )
        return self.store.commit(next_state, trace, artifact=artifact, report=report, review=review)

    def _current(self, context: WorkflowContext) -> WorkflowState:
        state = self.store.get(context.patient_id, context.workflow_id)
        if state.status in TERMINAL or state.status == S.AWAITING_REVIEW:
            raise HarnessError("execution_inactive")
        return state

    def record_protocol_event(
        self, context: WorkflowContext, event: str, fields: dict[str, Any]
    ) -> None:
        """Trusted adapters record content-free protocol events in the same durable ledger."""
        self._save(self._current(context), event, trace_fields=fields)

    def _consume(
        self,
        context: WorkflowContext,
        event: str,
        trace_fields: dict[str, Any],
        *,
        permission_key: str | None = None,
        permission_limit: int = 0,
        token_reservation: int = 0,
    ) -> WorkflowState:
        state = self._current(context)
        if state.deadline_at is None or utc_now() >= state.deadline_at:
            raise HarnessError("workflow_timeout")
        if state.steps_used >= state.policy.max_steps:
            raise HarnessError("step_budget_exhausted")
        if token_reservation > state.policy.max_tokens - state.tokens_reserved:
            raise HarnessError("token_budget_exhausted")
        calls = dict(state.permission_calls)
        if permission_key is not None:
            if state.tool_calls >= state.policy.max_tool_calls:
                raise HarnessError("tool_budget_exhausted")
            if calls.get(permission_key, 0) >= permission_limit:
                raise HarnessError("permission_budget_exhausted")
            calls[permission_key] = calls.get(permission_key, 0) + 1
        return self._save(
            state,
            event,
            trace_fields=trace_fields,
            steps_used=state.steps_used + 1,
            tool_calls=state.tool_calls + (permission_key is not None),
            permission_calls=calls,
            tokens_reserved=state.tokens_reserved + token_reservation,
            token_usage_status="incomplete" if token_reservation else state.token_usage_status,
        )

    async def _bounded(self, awaitable: Awaitable[T], context: WorkflowContext) -> T:
        # Do not wait indefinitely for an adapter that suppresses CancelledError.
        child = asyncio.ensure_future(awaitable)
        self._children.add(child)

        def finished(task: asyncio.Task[Any]) -> None:
            self._children.discard(task)
            if not task.cancelled():
                task.exception()  # Retrieve late errors without logging their payload.

        child.add_done_callback(finished)
        try:
            state = self._current(context)
            assert state.deadline_at is not None
            remaining = (state.deadline_at - utc_now()).total_seconds()
            limit = min(state.policy.step_timeout_seconds, max(remaining, 0))
            done, _ = await asyncio.wait({child}, timeout=limit)
            if not done:
                child.cancel()
                raise HarnessError("workflow_timeout" if remaining <= limit else "step_timeout")
            self._current(context)  # A remote/local cancellation wins over a late result.
            if utc_now() >= state.deadline_at:
                raise HarnessError("workflow_timeout")
            return child.result()
        except BaseException:
            child.cancel()
            raise

    def _validate_artifact(self, context: WorkflowContext, artifact: StepArtifact) -> None:
        if artifact.reference_retrieval is not None and (
            context.reference_request is None
            or artifact.reference_retrieval.request != context.reference_request
        ):
            raise HarnessError("inconsistent_evidence")
        if artifact.review_event is not None:
            raise HarnessError("invalid_transition")
        if len(artifact.model_dump_json().encode()) > 512 * 1024:
            raise HarnessError("artifact_limit_exceeded")
        if any(item.patient_id != context.patient_id for item in artifact.evidence) or any(
            claim.patient_id not in {None, context.patient_id} for claim in artifact.claims
        ):
            raise HarnessError("patient_scope_violation")
        if artifact.synthesis is not None and (
            artifact.synthesis.patient_id != context.patient_id
            or artifact.synthesis.retrieval_source_fingerprint != context.source_snapshot_sha256
        ):
            raise HarnessError("patient_scope_violation")
        if artifact.review_packet is not None and (
            (
                artifact.review_packet.patient_id,
                artifact.review_packet.workflow_id,
                artifact.review_packet.trace_id,
                artifact.review_packet.source_snapshot_sha256,
                artifact.review_packet.clinician_question,
                artifact.review_packet.as_of,
                artifact.review_packet.synthetic,
            )
            != (
                context.patient_id,
                context.workflow_id,
                context.trace_id,
                context.source_snapshot_sha256,
                context.agent_input.query,
                context.as_of,
                context.synthetic,
            )
        ):
            raise HarnessError("patient_scope_violation")

    async def _tool(
        self,
        context: WorkflowContext,
        definition: WorkflowDefinition,
        step: WorkflowStep,
        tool: ToolName,
        *,
        requested_patient: UUID | None = None,
        capability: _Access | None = None,
    ) -> StepArtifact:
        state = self._current(context)
        try:
            tool = ToolName(tool)
        except ValueError as exc:
            self._save(
                state,
                "policy_denied",
                status=S.FAILED,
                error_code="tool_denied",
                trace_fields={"error_code": "tool_denied"},
            )
            raise HarnessError("tool_denied") from exc
        permission = next(
            (
                p
                for p in definition.permissions
                if p.tool == tool and p.agent == step.agent and p.purpose == context.purpose
            ),
            None,
        )
        agent_capability = self.registry.agent_capabilities.get(step.agent) if step.agent else None
        capability_denied = agent_capability is not None and tool.value not in {
            *agent_capability.allowed_mcp_tools,
            *agent_capability.allowed_local_tools,
        }
        if (
            permission is None
            or capability_denied
            or tool not in self.registry.tools
            or requested_patient not in {None, context.patient_id}
        ):
            code = (
                "patient_scope_violation"
                if requested_patient not in {None, context.patient_id}
                else "tool_denied"
            )
            self._save(
                state,
                "policy_denied",
                status=S.FAILED,
                error_code=code,
                trace_fields={"tool": tool, "error_code": code},
            )
            raise HarnessError(code)
        fields = {"step_id": step.step_id, "agent": step.agent, "tool": tool}
        if (
            agent_capability is not None
            and sum(
                count
                for key, count in state.permission_calls.items()
                if key.startswith(f"{step.agent}:")
            )
            >= agent_capability.max_tool_calls
        ):
            raise HarnessError("permission_budget_exhausted")
        self._consume(
            context,
            "tool_started",
            fields,
            permission_key=f"{step.agent or 'workflow'}:{tool}",
            permission_limit=permission.max_calls,
        )
        started = perf_counter()
        result = await self._bounded(self.registry.tools[tool](context), context)
        if capability is not None and not capability.active:
            raise HarnessError("capability_expired")
        result = StepArtifact.model_validate(result.model_dump())
        self._validate_artifact(context, result)
        if result.tokens_used or result.model_generated:
            raise HarnessError("read_tool_returned_inference")
        self._save(
            self._current(context),
            "tool_finished",
            trace_fields={
                **fields,
                "elapsed_ms": (perf_counter() - started) * 1000,
                "artifact_sha256": checksum(result.model_dump(mode="json")),
            },
        )
        return result

    async def _step(
        self, context: WorkflowContext, definition: WorkflowDefinition, step: WorkflowStep
    ) -> StepArtifact:
        if step.tool is not None:
            return await self._tool(context, definition, step, step.tool)
        if step.operation is not None:
            return await self._operation(context, step)
        assert step.agent is not None
        handler = self.registry.agents.get(step.agent)
        if handler is None:
            raise HarnessError("agent_unavailable")
        state = self._current(context)
        remaining = state.policy.max_tokens - state.tokens_reserved
        capability = self.registry.agent_capabilities.get(step.agent)
        deterministic = capability is not None and not capability.model_required
        if remaining <= 0 and not deterministic:
            raise HarnessError("token_budget_exhausted")
        remaining_agents = sum(s.agent is not None for s in definition.steps[state.next_step :])
        allowance = 0 if deterministic else max(1, remaining // max(1, remaining_agents))
        self._consume(
            context,
            "agent_started",
            {"step_id": step.step_id, "agent": step.agent},
            token_reservation=allowance,
        )
        task = AgentTask(
            task_id=uuid5(context.workflow_id, step.step_id),
            workflow_id=context.workflow_id,
            patient_id=context.patient_id,
            trace_id=context.trace_id,
            agent=step.agent,
            step_id=step.step_id,
            remaining_tokens=allowance,
            as_of=context.as_of,
            deadline_at=state.deadline_at,
            agent_input=(
                AgentInput(query=context.agent_input.query, focus=context.agent_input.focus)
                if step.agent == AgentName.MEDICAL_EVIDENCE
                else AgentInput(
                    references=context.agent_input.references, claims=context.agent_input.claims
                )
                if step.agent == AgentName.VERIFICATION
                else AgentInput()
            ),
            input_evidence_ids=sorted(
                {
                    item.evidence_id
                    for artifact in self.store.artifacts(context.patient_id, context.workflow_id)
                    for item in artifact.evidence
                },
                key=str,
            ),
        )
        access = _Access(self, context, definition, step)
        started = perf_counter()
        try:
            result = await self._bounded(handler(task, access), context)
        finally:
            access.active = False
        result = AgentResult.model_validate(result.model_dump())
        if (result.task_id, result.workflow_id, result.patient_id, result.agent) != (
            task.task_id,
            task.workflow_id,
            task.patient_id,
            task.agent,
        ):
            raise HarnessError("agent_result_scope_violation")
        artifact = StepArtifact.model_validate(
            result.model_dump(exclude={"task_id", "workflow_id", "patient_id", "agent"})
        )
        if artifact.agent_output is not None and (
            artifact.agent_output.task_id != task.task_id
            or artifact.agent_output.workflow_id != context.workflow_id
            or artifact.agent_output.patient_id != context.patient_id
            or artifact.agent_output.trace_id != context.trace_id
            or artifact.agent_output.agent != step.agent
            or artifact.agent_output.as_of != context.as_of
        ):
            raise HarnessError("agent_result_scope_violation")
        self._validate_artifact(context, artifact)
        if capability is not None and (
            len(artifact.evidence) > capability.max_output_evidence
            or artifact.model_generated
            or artifact.tokens_used
        ):
            raise HarnessError("artifact_limit_exceeded")
        state = self._current(context)
        reserved = state.tokens_reserved - allowance + artifact.tokens_used
        usage = (
            "incomplete" if state.tokens_reserved - state.tokens_used > allowance else "complete"
        )
        if artifact.tokens_used > allowance:
            self._save(
                state,
                status=S.FAILED,
                error_code="token_budget_exhausted",
                tokens_used=state.tokens_used + artifact.tokens_used,
                tokens_reserved=reserved,
                token_usage_status=usage,
            )
            raise HarnessError("token_budget_exhausted")
        self._save(
            state,
            "agent_finished",
            tokens_used=state.tokens_used + artifact.tokens_used,
            tokens_reserved=reserved,
            token_usage_status=usage,
            trace_fields={
                "step_id": step.step_id,
                "agent": step.agent,
                "elapsed_ms": (perf_counter() - started) * 1000,
                "artifact_sha256": checksum(artifact.model_dump(mode="json")),
            },
        )
        return artifact

    async def _operation(self, context: WorkflowContext, step: WorkflowStep) -> StepArtifact:
        assert step.operation is not None
        operation = self.registry.operations.get(step.operation)
        if operation is None:
            raise HarnessError("operation_unavailable")
        state = self._current(context)
        reservation = state.policy.max_tokens - state.tokens_reserved if operation.uses_model else 0
        if operation.uses_model and reservation <= 0:
            raise HarnessError("token_budget_exhausted")
        fields = {"step_id": step.step_id, "operation": step.operation}
        self._consume(context, "operation_started", fields, token_reservation=reservation)
        started = perf_counter()
        try:
            artifact = await self._bounded(operation.handler(context, reservation), context)
            artifact = StepArtifact.model_validate(artifact.model_dump())
            self._validate_artifact(context, artifact)
            if operation.uses_model and not artifact.model_generated:
                raise HarnessError("generation_artifact_invalid")
            if not operation.uses_model and artifact.tokens_used:
                raise HarnessError("generation_artifact_invalid")
            current = self._current(context)
            reserved = current.tokens_reserved - reservation + artifact.tokens_used
            changes: dict[str, Any] = dict(
                tokens_reserved=reserved,
                tokens_used=current.tokens_used + artifact.tokens_used,
                token_usage_status="complete"
                if operation.uses_model
                else current.token_usage_status,
            )
            if artifact.tokens_used > reservation:
                self._save(current, status=S.FAILED, error_code="token_budget_exhausted", **changes)
                raise HarnessError("token_budget_exhausted")
            self._save(
                current,
                "operation_finished",
                **changes,
                trace_fields={
                    **fields,
                    "elapsed_ms": (perf_counter() - started) * 1000,
                    "artifact_sha256": checksum(artifact.model_dump(mode="json")),
                },
            )
            return artifact
        except Exception as exc:
            try:
                self._save(
                    self._current(context),
                    "operation_failed",
                    trace_fields={
                        **fields,
                        "elapsed_ms": (perf_counter() - started) * 1000,
                        "error_code": exc.code
                        if isinstance(exc, HarnessError)
                        else "execution_failed",
                    },
                )
            except HarnessError:
                pass
            raise

    async def start(self, patient_id: UUID, workflow_id: UUID) -> WorkflowState:
        """Start on this process's event loop; persisted state remains authoritative."""
        state = self.store.get(patient_id, workflow_id)
        if state.status != S.PENDING:
            return state
        definition = self.registry.definition(state.workflow_name, state.workflow_version)
        if state.policy != definition.policy or state.definition_sha256 != definition.fingerprint():
            raise HarnessError("workflow_version_unavailable")
        task = asyncio.create_task(self.execute(patient_id, workflow_id))
        self._background.add(task)

        def finished(done: asyncio.Task[WorkflowState]) -> None:
            self._background.discard(done)
            if not done.cancelled():
                done.exception()  # Never log clinical adapter exception payloads.

        task.add_done_callback(finished)
        # execute claims RUNNING synchronously before its first await. A repeated
        # start therefore observes the existing run rather than dispatching again.
        await asyncio.sleep(0)
        return self.store.get(patient_id, workflow_id)

    async def execute(self, patient_id: UUID, workflow_id: UUID) -> WorkflowState:
        state = self.store.get(patient_id, workflow_id)
        if state.status in TERMINAL or state.status == S.AWAITING_REVIEW:
            return state  # Idempotent replay/resume never bypasses human review.
        if state.status != S.PENDING:
            if (
                workflow_id not in self._active
                and state.deadline_at
                and utc_now() >= state.deadline_at
            ):
                return self._save(
                    state, "interrupted", status=S.FAILED, error_code="interrupted_execution"
                )
            raise HarnessError("execution_already_running")
        definition = self.registry.definition(state.workflow_name, state.workflow_version)
        if state.policy != definition.policy or state.definition_sha256 != definition.fingerprint():
            raise HarnessError("workflow_version_unavailable")
        state = self._save(
            state,
            status=S.RUNNING,
            deadline_at=utc_now() + timedelta(seconds=state.policy.timeout_seconds),
        )
        current_task = asyncio.current_task()
        assert current_task is not None
        self._active[workflow_id] = current_task
        context = state.context
        try:
            for index in range(state.next_step, len(definition.steps)):
                step = definition.steps[index]
                for attempt in range(1, state.policy.retry_limit + 2):
                    try:
                        artifact = await self._step(context, definition, step)
                        break
                    except (RetryableFailure, HarnessError) as exc:
                        transient = isinstance(exc, RetryableFailure) or exc.code == "step_timeout"
                        if not transient or attempt > state.policy.retry_limit:
                            if isinstance(exc, RetryableFailure):
                                raise HarnessError("retry_exhausted") from None
                            raise
                        self._save(
                            self._current(context),
                            "retry",
                            trace_fields={
                                "step_id": step.step_id,
                                "attempt": attempt,
                                "error_code": "step_timeout"
                                if exc.code == "step_timeout"
                                else "transient_adapter_failure",
                            },
                        )
                self._consume(context, "checkpoint", {"step_id": step.step_id})
                state = self._save(self._current(context), status=S.VERIFYING, artifact=artifact)
                report = await self._bounded(
                    self.checkpoint(context, self.store.artifacts(patient_id, workflow_id)), context
                )
                if report.patient_id != patient_id:
                    raise HarnessError("patient_scope_violation")
                if (
                    report.reference_integrity != "passed"
                    or report.outcome != "requires_human_review"
                ):
                    return self._save(
                        self._current(context),
                        report=report,
                        status=S.FAILED,
                        error_code="evidence_verification_failed",
                    )
                if index == len(definition.steps) - 1 and (
                    not report.claims
                    or not any(source.status == "available" for source in report.sources)
                ):
                    return self._save(
                        self._current(context),
                        report=report,
                        status=S.FAILED,
                        error_code="insufficient_evidence",
                    )
                if index == len(definition.steps) - 1:
                    review = ReviewRequest(
                        review_id=uuid4(),
                        workflow_id=workflow_id,
                        patient_id=patient_id,
                        report_id=report.report_id,
                        requested_at=utc_now(),
                    )
                    return self._save(
                        self._current(context),
                        report=report,
                        review=review,
                        status=S.AWAITING_REVIEW,
                        next_step=index + 1,
                    )
                state = self._save(
                    self._current(context), report=report, status=S.RUNNING, next_step=index + 1
                )
        except asyncio.CancelledError:
            current = self.store.get(patient_id, workflow_id)
            if current.status == S.CANCELLED:
                return current  # Explicit cancel still completes the waiting HTTP response.
            if current.status not in TERMINAL:
                self._save(current, status=S.CANCELLED, error_code="execution_cancelled")
            raise
        except Exception as exc:
            current = self.store.get(patient_id, workflow_id)
            if current.status in TERMINAL:
                return current
            return self._save(
                current,
                status=S.FAILED,
                error_code=exc.code if isinstance(exc, HarnessError) else "execution_failed",
            )
        finally:
            self._active.pop(workflow_id, None)
        raise AssertionError("a registered workflow must contain steps")

    def cancel(self, patient_id: UUID, workflow_id: UUID) -> WorkflowState:
        state = self.store.get(patient_id, workflow_id)
        if state.status in TERMINAL:
            return state
        result = self._save(state, status=S.CANCELLED, error_code="execution_cancelled")
        task = self._active.get(workflow_id)
        if task:
            task.cancel()
        return result

    async def review(
        self, patient_id: UUID, workflow_id: UUID, decision: ReviewDecision, *, actor_id: str
    ) -> WorkflowState:
        view = self.store.view(patient_id, workflow_id)
        state, review = view.state, view.review
        desired = {
            "accept": "accepted",
            "APPROVE": "accepted",
            "reject": "rejected",
            "REJECT": "rejected",
            "REQUEST_REVISION": "revision_requested",
        }[decision.decision]
        if review is None or review.review_id != decision.review_id:
            raise HarnessError("review_not_found")
        if review.status == desired:
            if review.decided_by != actor_id or review.comment != decision.comment:
                raise HarnessError("idempotency_conflict")
            return state
        if state.status != S.AWAITING_REVIEW or review.status != "pending":
            raise HarnessError("invalid_transition")
        if desired == "accepted":
            # Re-resolve canonical sources after the possibly long review pause.
            try:
                report = await self._review_checkpoint(state)
            except Exception:
                return self._save(state, status=S.FAILED, error_code="review_source_unavailable")
            if (
                view.verification is None
                or report.report_id != review.report_id
                or report.patient_id != patient_id
                or report.reference_integrity != "passed"
                or report.outcome != "requires_human_review"
            ):
                return self._save(state, status=S.FAILED, error_code="review_sources_changed")
        decided = review.model_copy(
            update={
                "status": desired,
                "decided_by": actor_id,
                "decided_at": utc_now(),
                "comment": decision.comment,
            }
        )
        try:
            return self._save(
                state,
                "review_accepted"
                if desired == "accepted"
                else "review_revision_requested"
                if desired == "revision_requested"
                else "review_rejected",
                trace_fields={"actor_sha256": checksum(actor_id)},
                review=decided,
                status=S.COMPLETED if desired == "accepted" else S.FAILED,
                error_code=None
                if desired == "accepted"
                else "review_revision_requested"
                if desired == "revision_requested"
                else "review_rejected",
            )
        except HarnessError as exc:
            if exc.code != "sources_changed":
                raise
            return self._save(state, status=S.FAILED, error_code="review_sources_changed")

    async def _review_checkpoint(self, state: WorkflowState) -> VerificationReport:
        context = state.context
        child = asyncio.ensure_future(
            self.checkpoint(context, self.store.artifacts(context.patient_id, context.workflow_id))
        )
        self._children.add(child)

        def finished(task: asyncio.Task[Any]) -> None:
            self._children.discard(task)
            if not task.cancelled():
                task.exception()

        child.add_done_callback(finished)
        try:
            done, _ = await asyncio.wait({child}, timeout=state.policy.step_timeout_seconds)
            if not done:
                raise HarnessError("step_timeout")
            return child.result()
        finally:
            if not child.done():
                child.cancel()

    async def close(self) -> None:
        tasks = list(set(self._active.values()) | self._background)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks, timeout=1)
        for child in list(self._children):
            child.cancel()
