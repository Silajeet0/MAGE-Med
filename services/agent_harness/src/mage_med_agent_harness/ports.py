"""Narrow persistence and canonical-verification adapters owned by the application."""

from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

from mage_med_contracts.harness import (
    ExecutionTrace,
    ReviewRequest,
    StepArtifact,
    WorkflowContext,
    WorkflowState,
    WorkflowView,
)
from mage_med_contracts.verification import VerificationReport


class WorkflowStore(Protocol):
    def create(self, state: WorkflowState) -> WorkflowState: ...
    def get(self, patient_id: UUID, workflow_id: UUID) -> WorkflowState: ...
    def commit(
        self,
        state: WorkflowState,
        trace: ExecutionTrace,
        *,
        artifact: StepArtifact | None = None,
        report: VerificationReport | None = None,
        review: ReviewRequest | None = None,
    ) -> WorkflowState: ...
    def artifacts(self, patient_id: UUID, workflow_id: UUID) -> list[StepArtifact]: ...
    def view(self, patient_id: UUID, workflow_id: UUID) -> WorkflowView: ...
    def traces(self, patient_id: UUID, workflow_id: UUID) -> list[ExecutionTrace]: ...


Checkpoint = Callable[[WorkflowContext, list[StepArtifact]], Awaitable[VerificationReport]]
