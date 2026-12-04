"""Allowlisted ledger projection. Never serialize clinical artifacts wholesale."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid5

from mage_med_contracts.harness import ExecutionTrace, WorkflowView
from mage_med_contracts.operations import ExecutionSpan, WorkflowObservation

# Variable metadata outside these known public labels is represented by a digest.
PUBLIC_MODELS = {
    "qwen2.5:0.5b",
    "llama3.2:latest",
    "llama3:latest",
    "sentence-transformers/all-MiniLM-L6-v2",
}
PARAMETERS = {
    "agent_capability_versions",
    "verifier_version",
    "retrieval_configuration",
    "context_configuration",
    "dataset_versions",
    "reference_version",
    "index_type",
    "index_schema_version",
    "embedding_normalization",
    "graph_schema_versions",
    "tool_contract_version",
    "workflow_version",
    "definition_sha256",
    "policy_sha256",
    "capabilities_sha256",
    "tool_contract_sha256",
    "graph_schema_sha256",
    "dataset_manifests_sha256",
    "dataset_versions_sha256",
    "reference_corpus",
    "reference_version_sha256",
    "reference_manifest_sha256",
    "embedding_model",
    "embedding_revision",
    "embedding_dimensions",
    "index_configuration_sha256",
    "preprocessing",
    "llm_model",
    "llm_identity_sha256",
    "llm_digest",
    "provider",
    "prompt_version",
    "prompt_sha256",
    "output_schema_sha256",
    "output_schema_version",
    "context_configuration_sha256",
    "retrieval_configuration_sha256",
    "retrieval_mode",
}


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def error_category(
    code: str | None,
) -> Literal["timeout", "dependency", "validation", "policy", "execution"] | None:
    if not code:
        return None
    if "timeout" in code:
        return "timeout"
    if any(word in code for word in ("denied", "scope", "budget", "permission")):
        return "policy"
    if "unavailable" in code:
        return "dependency"
    if any(word in code for word in ("invalid", "verification", "source", "citation")):
        return "validation"
    return "execution"


def project(
    view: WorkflowView,
    events: list[ExecutionTrace],
    requests: list[Any],
    parameters: dict[str, str],
) -> WorkflowObservation:
    state = view.state
    context = state.context
    root = context.workflow_id
    spans: list[ExecutionSpan] = []
    active: list[tuple[str, ExecutionSpan]] = []
    attempts: dict[str, int] = {}
    execution_end = next(
        (e for e in events if e.state in {"AWAITING_REVIEW", "FAILED", "CANCELLED", "COMPLETED"}),
        None,
    )
    start_event = next((e for e in events if e.state == "RUNNING"), None)
    root_span = ExecutionSpan(
        span_id=root,
        parent_id=None,
        stage="execution",
        started_at=start_event.timestamp if start_event else state.created_at,
        outcome="pending_review"
        if execution_end and execution_end.state == "AWAITING_REVIEW"
        else "failed"
        if state.status == "FAILED"
        else "cancelled"
        if state.status == "CANCELLED"
        else "running",
    )
    if execution_end:
        root_span.ended_at = execution_end.timestamp
        root_span.duration_ms = max(
            0, (execution_end.timestamp - root_span.started_at).total_seconds() * 1000
        )
    if execution_end and execution_end.state == "FAILED":
        root_span.error_category = error_category(state.error_code)
        root_span.error_sha256 = digest(state.error_code) if state.error_code else None
    spans.append(root_span)

    def close(
        span: ExecutionSpan,
        end: datetime,
        outcome: Any,
        elapsed: float | None = None,
        code: str | None = None,
    ) -> None:
        span.ended_at, span.outcome = end, outcome
        span.duration_ms = (
            elapsed
            if elapsed is not None
            else max(0, (end - span.started_at).total_seconds() * 1000)
        )
        span.error_category = error_category(code)
        span.error_sha256 = digest(code) if code else None

    for event in events:
        name = event.event
        identifier = uuid5(context.trace_id, f"event:{event.sequence}")
        parent = active[-1][1].span_id if active else root
        if name in {"agent_started", "tool_started", "operation_started", "checkpoint"}:
            kind = (
                "verification"
                if name == "checkpoint"
                else "agent"
                if name == "agent_started"
                else "tool"
                if name == "tool_started"
                else "generation"
                if event.operation and "synthesis" in event.operation.value
                else "composition"
            )
            key = f"{kind}:{event.step_id}"
            attempts[key] = attempts.get(key, 0) + 1
            span = ExecutionSpan.model_validate(
                dict(
                    span_id=identifier,
                    parent_id=parent,
                    stage=kind,
                    started_at=event.timestamp,
                    outcome="running",
                    attempt=attempts[key],
                    agent_task_id=uuid5(root, event.step_id)
                    if kind == "agent" and event.step_id
                    else None,
                )
            )
            spans.append(span)
            active.append((kind, span))
        elif name in {"agent_finished", "tool_finished", "operation_finished", "operation_failed"}:
            if active:
                _, span = active.pop()
                close(
                    span,
                    event.timestamp,
                    "failed" if event.error_code else "succeeded",
                    event.elapsed_ms,
                    event.error_code,
                )
        elif (
            name == "state_changed"
            and active
            and active[-1][0] == "verification"
            and event.state != "VERIFYING"
        ):
            close(
                active.pop()[1],
                event.timestamp,
                "failed" if event.error_code else "succeeded",
                code=event.error_code,
            )
        elif name in {"mcp_server_call", "mcp_client_call"}:
            # Both sides share the call ID; server elapsed time is the actual read boundary.
            if name == "mcp_server_call":
                span = ExecutionSpan(
                    span_id=identifier,
                    parent_id=parent,
                    stage="mcp",
                    started_at=event.timestamp - timedelta(milliseconds=event.elapsed_ms or 0),
                    outcome="running",
                    mcp_call_id=event.mcp_call_id,
                )
                close(
                    span,
                    event.timestamp,
                    "failed" if event.error_code else "succeeded",
                    event.elapsed_ms,
                    event.error_code,
                )
                spans.append(span)
                if event.retrieval_elapsed_ms is not None:
                    spans.append(
                        ExecutionSpan(
                            span_id=uuid5(identifier, "retrieval"),
                            parent_id=identifier,
                            stage="retrieval",
                            started_at=event.timestamp
                            - timedelta(milliseconds=event.retrieval_elapsed_ms),
                            ended_at=event.timestamp,
                            duration_ms=event.retrieval_elapsed_ms,
                            outcome="succeeded",
                        )
                    )
        elif name.startswith("a2a_") and event.a2a_task_id:
            span = ExecutionSpan(
                span_id=identifier,
                parent_id=parent,
                stage="a2a",
                started_at=event.timestamp,
                ended_at=event.timestamp,
                duration_ms=0,
                outcome="failed"
                if name == "a2a_failed"
                else "cancelled"
                if name == "a2a_cancelled"
                else "succeeded",
                a2a_task_id=event.a2a_task_id,
                a2a_message_id=event.a2a_message_id,
                error_category=error_category(event.error_code),
                error_sha256=digest(event.error_code) if event.error_code else None,
            )
            spans.append(span)
        elif name in {"policy_denied", "retry"}:
            spans.append(
                ExecutionSpan(
                    span_id=identifier,
                    parent_id=parent,
                    stage="retry" if name == "retry" else "policy_denial",
                    started_at=event.timestamp,
                    ended_at=event.timestamp,
                    duration_ms=0,
                    outcome="denied" if name == "policy_denied" else "failed",
                    error_category=error_category(event.error_code),
                    error_sha256=digest(event.error_code) if event.error_code else None,
                    attempt=event.attempt or 1,
                )
            )
        if name == "retry" or event.state in {"FAILED", "CANCELLED"}:
            while active:
                close(
                    active.pop()[1],
                    event.timestamp,
                    "cancelled" if event.state == "CANCELLED" else "failed",
                    code=event.error_code or state.error_code,
                )
    task_groups: dict[UUID, list[ExecutionSpan]] = {}
    for span in spans:
        if span.stage == "a2a" and span.a2a_task_id:
            task_groups.setdefault(span.a2a_task_id, []).append(span)
    for task_id, group in task_groups.items():
        last = group[-1]
        task_span = ExecutionSpan(
            span_id=task_id,
            parent_id=group[0].parent_id,
            stage="a2a",
            started_at=group[0].started_at,
            ended_at=last.ended_at,
            duration_ms=max(0, (last.started_at - group[0].started_at).total_seconds() * 1000),
            outcome=last.outcome,
            a2a_task_id=task_id,
        )
        for item in group:
            item.parent_id = task_id
        spans.append(task_span)
    review_gate_failed = state.error_code in {"review_source_unavailable", "review_sources_changed"}
    for row in requests:
        start = (
            row.started_at.replace(tzinfo=UTC) if row.started_at.tzinfo is None else row.started_at
        )
        end = row.ended_at.replace(tzinfo=UTC) if row.ended_at.tzinfo is None else row.ended_at
        spans.append(
            ExecutionSpan(
                span_id=UUID(row.request_id),
                parent_id=root,
                stage="review" if row.stage == "review" else "api",
                started_at=start,
                ended_at=end,
                duration_ms=row.duration_ms,
                outcome="denied"
                if row.http_status in {401, 403}
                else "failed"
                if row.http_status >= 400
                else "failed"
                if row.stage == "review" and review_gate_failed
                else "succeeded",
                error_category=error_category(state.error_code)
                if row.stage == "review" and review_gate_failed
                else None,
                request_sha256=row.request_sha256,
                http_status=row.http_status,
                review_event_id=view.review.review_id
                if row.stage == "review" and view.review and view.review.decided_at
                else None,
            )
        )
    if view.review and view.review.decided_at:
        review = view.review
        assert review.decided_at is not None
        spans.append(
            ExecutionSpan(
                span_id=review.review_id,
                parent_id=root,
                stage="review",
                started_at=review.decided_at,
                ended_at=review.decided_at,
                duration_ms=0,
                outcome="approved"
                if review.status == "accepted"
                else "rejected"
                if review.status == "rejected"
                else "revision_requested",
                review_event_id=review.review_id,
            )
        )
    metrics: dict[str, float] = {
        "mcp_calls": sum(e.event == "mcp_server_call" for e in events),
        "a2a_tasks": len({e.a2a_task_id for e in events if e.a2a_task_id}),
        "agent_executions": sum(e.event == "agent_started" for e in events),
        "agent_failures": sum(s.stage == "agent" and s.outcome == "failed" for s in spans),
        "tool_failures": sum(s.stage == "tool" and s.outcome == "failed" for s in spans),
        "review_gate_failures": float(review_gate_failed),
        "blocked_dependencies": float(root_span.error_category == "dependency"),
        "approved_artifacts": float(bool(view.review and view.review.status == "accepted")),
        "rejected_artifacts": float(bool(view.review and view.review.status == "rejected")),
        "pending_review_artifacts": float(state.status == "AWAITING_REVIEW"),
        "retries": sum(e.event == "retry" for e in events),
        "structured_output_failures": sum(
            e.event == "operation_failed" and e.error_code == "llm_output_invalid" for e in events
        ),
        "timeouts": sum(s.error_category == "timeout" for s in spans),
        "policy_denials": sum(e.event == "policy_denied" for e in events),
    }
    if root_span.duration_ms is not None:
        metrics["execution_duration_ms"] = root_span.duration_ms
    for stage in ("agent", "tool", "verification", "generation", "retrieval"):
        metrics[stage + "_duration_ms"] = sum(s.duration_ms or 0 for s in spans if s.stage == stage)
    if view.verification:
        verification_spans = [s for s in spans if s.stage == "verification"]
        if verification_spans:
            verification_spans[-1].verification_report_id = view.verification.report_id
        metrics["available_citation_sources"] = sum(
            s.status == "available" for s in view.verification.sources
        )
        metrics["unavailable_citation_sources"] = sum(
            s.status != "available" for s in view.verification.sources
        )
        metrics["verification_passed"] = float(view.verification.reference_integrity == "passed")
        if view.verification.reference_report:
            reference = view.verification.reference_report
            metrics["mixed_available_citation_sources"] = sum(
                v == "available" for v in reference.source_checks.values()
            )
            metrics["mixed_unavailable_citation_sources"] = sum(
                v != "available" for v in reference.source_checks.values()
            )
            metrics["mixed_unsupported_claims"] = sum(
                c.status == "UNSUPPORTED" for c in reference.claims
            )
            metrics["mixed_indeterminate_claims"] = sum(
                c.status == "INDETERMINATE" for c in reference.claims
            )
    return WorkflowObservation(
        workflow_id=root,
        trace_id=context.trace_id,
        revision=state.revision,
        state=state.status.value,
        synthetic=context.synthetic,
        spans=spans,
        parameters=parameters,
        metrics=metrics,
        tracking_status="pending",
        mlflow_runs={},
    )
