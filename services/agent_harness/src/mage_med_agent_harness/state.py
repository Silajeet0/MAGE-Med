"""One allowlisted transition table, shared by execution and persistence."""

from mage_med_contracts.harness import ExecutionStatus as S

TRANSITIONS: dict[S, frozenset[S]] = {
    S.PENDING: frozenset({S.RUNNING, S.FAILED, S.CANCELLED}),
    S.RUNNING: frozenset({S.VERIFYING, S.FAILED, S.CANCELLED}),
    S.VERIFYING: frozenset({S.RUNNING, S.AWAITING_REVIEW, S.FAILED, S.CANCELLED}),
    S.AWAITING_REVIEW: frozenset({S.COMPLETED, S.FAILED, S.CANCELLED}),
    S.COMPLETED: frozenset(),
    S.FAILED: frozenset(),
    S.CANCELLED: frozenset(),
}

SAFE_CODES = frozenset(
    {
        "invalid_transition",
        "invalid_tool_registration",
        "invalid_agent_registration",
        "invalid_workflow_registration",
        "tool_unavailable",
        "agent_unavailable",
        "workflow_version_unavailable",
        "capability_expired",
        "execution_inactive",
        "workflow_timeout",
        "step_timeout",
        "step_budget_exhausted",
        "tool_budget_exhausted",
        "permission_budget_exhausted",
        "artifact_limit_exceeded",
        "patient_scope_violation",
        "tool_denied",
        "read_tool_returned_inference",
        "token_budget_exhausted",
        "agent_result_scope_violation",
        "interrupted_execution",
        "execution_already_running",
        "retry_exhausted",
        "evidence_verification_failed",
        "insufficient_evidence",
        "execution_cancelled",
        "execution_failed",
        "review_not_found",
        "review_source_unavailable",
        "review_sources_changed",
        "review_rejected",
        "review_revision_requested",
        "idempotency_conflict",
        "workflow_not_found",
        "checkpoint_conflict",
        "workflow_scope_changed",
        "trace_scope_violation",
        "sources_changed",
        "inconsistent_evidence",
        "transient_adapter_failure",
        "mcp_unavailable",
        "mcp_timeout",
        "mcp_invalid_arguments",
        "mcp_scope_denied",
        "mcp_tool_denied",
        "mcp_invalid_result",
        "mcp_schema_mismatch",
        "mcp_source_unavailable",
        "mcp_auth_required",
        "mcp_execution_inactive",
        "mcp_source_changed",
        "a2a_unavailable",
        "a2a_timeout",
        "a2a_scope_denied",
        "a2a_invalid_payload",
        "a2a_invalid_card",
        "a2a_invalid_artifact",
        "a2a_task_failed",
        "a2a_capacity_exceeded",
        "operation_unavailable",
        "invalid_operation_registration",
        "generation_artifact_invalid",
        "missing_notes",
        "missing_structured_history",
        "no_retrieved_evidence",
        "empty_patient_graph",
        "no_vector_evidence",
        "llm_unavailable",
        "llm_timeout",
        "llm_invalid_citations",
        "llm_output_invalid",
        "llm_context_limit",
        "llm_usage_unavailable",
        "reference_unavailable",
        "no_reference_concepts",
        "reference_scope_denied",
    }
)


class HarnessError(RuntimeError):
    """Only a fixed safe code is emitted, never underlying clinical payloads."""

    def __init__(self, code: str) -> None:
        self.code = code if code in SAFE_CODES else "execution_failed"
        super().__init__(self.code)


class RetryableFailure(HarnessError):
    """Trusted adapter explicitly declares a transient read/inference failure."""


def check_transition(before: S, after: S) -> None:
    if before != after and after not in TRANSITIONS[before]:
        raise HarnessError("invalid_transition")
