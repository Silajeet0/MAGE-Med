"""Privacy-safe projections of actual workflow events, without patient identifiers."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class OperationalContract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExecutionSpan(OperationalContract):
    span_id: UUID
    parent_id: UUID | None
    stage: Literal[
        "execution",
        "agent",
        "tool",
        "generation",
        "composition",
        "verification",
        "retrieval",
        "mcp",
        "a2a",
        "review",
        "api",
        "policy_denial",
        "retry",
    ]
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    duration_ms: float | None = Field(default=None, ge=0)
    outcome: Literal[
        "running",
        "succeeded",
        "failed",
        "cancelled",
        "pending_review",
        "approved",
        "rejected",
        "revision_requested",
        "denied",
    ]
    error_category: (
        Literal["timeout", "dependency", "validation", "policy", "cancelled", "execution"] | None
    ) = None
    error_sha256: str | None = None
    attempt: int = Field(default=1, ge=1)
    mcp_call_id: UUID | None = None
    a2a_task_id: UUID | None = None
    a2a_message_id: UUID | None = None
    agent_task_id: UUID | None = None
    review_event_id: UUID | None = None
    request_sha256: str | None = None
    inference_id: UUID | None = None
    verification_report_id: UUID | None = None
    http_status: int | None = None


class WorkflowObservation(OperationalContract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    workflow_id: UUID
    trace_id: UUID
    revision: int
    state: Literal[
        "PENDING", "RUNNING", "VERIFYING", "AWAITING_REVIEW", "COMPLETED", "FAILED", "CANCELLED"
    ]
    synthetic: bool
    spans: list[ExecutionSpan]
    parameters: dict[str, str]
    metrics: dict[str, float]
    tracking_status: Literal["pending", "recorded", "degraded", "disabled", "not_recorded"]
    tracking_error: (
        Literal["mlflow_unavailable_or_write_failed", "tracking_projection_unavailable"] | None
    ) = None
    mlflow_runs: dict[str, str]


class OperationsSummary(OperationalContract):
    window_start: AwareDatetime
    window_end: AwareDatetime
    sample_count: int
    legacy_untracked_count: int
    truncated: bool
    outcomes: dict[str, int]
    counts: dict[str, int]
    latency_sample_count: int
    mean_latency_ms: float | None
    p50_latency_ms: float | None
    p95_latency_ms: float | None
    tracking: dict[str, int]
