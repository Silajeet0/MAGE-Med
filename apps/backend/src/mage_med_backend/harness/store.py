"""Transactional compare-and-swap checkpoints; no clinical table mutations."""

from collections.abc import Callable
from uuid import UUID

from mage_med_agent_harness.state import HarnessError, check_transition
from mage_med_contracts.harness import ExecutionStatus as S
from mage_med_contracts.harness import (
    ExecutionTrace,
    ReviewRequest,
    StepArtifact,
    WorkflowContext,
    WorkflowState,
    WorkflowView,
)
from mage_med_contracts.verification import VerificationReport
from sqlalchemy import Engine, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mage_med_backend.persistence.models import (
    WorkflowArtifactRecord,
    WorkflowRecord,
    WorkflowTraceRecord,
)


class SqliteWorkflowStore:
    def __init__(self, engine: Engine, source_guard: Callable[[WorkflowContext], object]) -> None:
        self.engine = engine
        self.source_guard = source_guard

    def create(self, state: WorkflowState) -> WorkflowState:
        try:
            with Session(self.engine) as session, session.begin():
                session.add(
                    WorkflowRecord(
                        internal_id=str(state.context.workflow_id),
                        patient_id=str(state.context.patient_id),
                        actor_id=state.context.actor_id,
                        idempotency_key=str(state.idempotency_key),
                        revision=0,
                        status=state.status.value,
                        state_json=state.model_dump(mode="json"),
                    )
                )
                session.flush()
                trace = ExecutionTrace(
                    workflow_id=state.context.workflow_id,
                    trace_id=state.context.trace_id,
                    sequence=1,
                    timestamp=state.created_at,
                    event="created",
                    state=state.status,
                )
                session.add(
                    WorkflowTraceRecord(
                        workflow_id=str(state.context.workflow_id),
                        sequence=1,
                        trace_json=trace.model_dump(mode="json"),
                    )
                )
        except IntegrityError:
            existing = self.get(state.context.patient_id, state.context.workflow_id)
            if existing.request_sha256 != state.request_sha256:
                raise HarnessError("idempotency_conflict") from None
            return existing
        return state

    def _record(self, session: Session, patient_id: UUID, workflow_id: UUID) -> WorkflowRecord:
        row = session.scalar(
            select(WorkflowRecord).where(
                WorkflowRecord.internal_id == str(workflow_id),
                WorkflowRecord.patient_id == str(patient_id),
            )
        )
        if row is None:
            raise HarnessError("workflow_not_found")
        return row

    def get(self, patient_id: UUID, workflow_id: UUID) -> WorkflowState:
        with Session(self.engine) as session:
            return WorkflowState.model_validate(
                self._record(session, patient_id, workflow_id).state_json
            )

    def commit(
        self,
        state: WorkflowState,
        trace: ExecutionTrace,
        *,
        artifact: StepArtifact | None = None,
        report: VerificationReport | None = None,
        review: ReviewRequest | None = None,
    ) -> WorkflowState:
        with Session(self.engine) as session, session.begin():
            # Serialize source publication with clinical writers in every process.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            row = self._record(session, state.context.patient_id, state.context.workflow_id)
            old = WorkflowState.model_validate(row.state_json)
            if old.revision != state.revision - 1:
                raise HarnessError("checkpoint_conflict")
            if (
                old.context != state.context
                or old.policy != state.policy
                or old.workflow_name != state.workflow_name
                or old.workflow_version != state.workflow_version
                or old.definition_sha256 != state.definition_sha256
                or old.request_sha256 != state.request_sha256
                or old.idempotency_key != state.idempotency_key
            ):
                raise HarnessError("workflow_scope_changed")
            check_transition(old.status, state.status)
            if old.status in {S.COMPLETED, S.FAILED, S.CANCELLED}:
                raise HarnessError("invalid_transition")
            if state.status == S.COMPLETED and (
                review is None
                or review.status != "accepted"
                or review.decided_by is None
                or review.decided_at is None
                or row.review_json is None
                or str(review.review_id) != row.review_json["review_id"]
                or row.verification_json is None
                or row.verification_json["reference_integrity"] != "passed"
                or row.verification_json["outcome"] != "requires_human_review"
                or str(review.report_id) != row.verification_json["report_id"]
                or trace.event != "review_accepted"
                or trace.actor_sha256 is None
            ):
                raise HarnessError("invalid_transition")
            if (
                trace.workflow_id != state.context.workflow_id
                or trace.trace_id != state.context.trace_id
                or trace.sequence != state.revision + 1
                or trace.state != state.status
            ):
                raise HarnessError("trace_scope_violation")
            if report is not None and report.patient_id != state.context.patient_id:
                raise HarnessError("patient_scope_violation")
            if report is not None or state.status == S.COMPLETED:
                self.source_guard(state.context)
            if review is not None and (
                review.patient_id != state.context.patient_id
                or review.workflow_id != state.context.workflow_id
            ):
                raise HarnessError("patient_scope_violation")
            # Revision predicate prevents lost cancellation/review across workers.
            values = dict(
                state_json=state.model_dump(mode="json"),
                revision=state.revision,
                status=state.status.value,
            )
            if report is not None:
                values["verification_json"] = report.model_dump(mode="json")
            if review is not None:
                values["review_json"] = review.model_dump(mode="json")
            changed = session.execute(
                update(WorkflowRecord)
                .where(
                    WorkflowRecord.internal_id == str(state.context.workflow_id),
                    WorkflowRecord.revision == old.revision,
                )
                .values(**values)
                .returning(WorkflowRecord.internal_id)
            )
            if changed.scalar_one_or_none() is None:
                raise HarnessError("checkpoint_conflict")
            session.add(
                WorkflowTraceRecord(
                    workflow_id=str(state.context.workflow_id),
                    sequence=trace.sequence,
                    trace_json=trace.model_dump(mode="json"),
                )
            )
            if artifact is not None:
                session.add(
                    WorkflowArtifactRecord(
                        workflow_id=str(state.context.workflow_id),
                        sequence=trace.sequence,
                        artifact_json=artifact.model_dump(mode="json"),
                    )
                )
        return state

    def artifacts(self, patient_id: UUID, workflow_id: UUID) -> list[StepArtifact]:
        with Session(self.engine) as session:
            self._record(session, patient_id, workflow_id)
            return [
                StepArtifact.model_validate(row.artifact_json)
                for row in session.scalars(
                    select(WorkflowArtifactRecord)
                    .where(WorkflowArtifactRecord.workflow_id == str(workflow_id))
                    .order_by(WorkflowArtifactRecord.sequence)
                )
            ]

    def view(self, patient_id: UUID, workflow_id: UUID) -> WorkflowView:
        with Session(self.engine) as session:
            row = self._record(session, patient_id, workflow_id)
            packet = next(
                (
                    artifact.review_packet
                    for artifact in reversed(self.artifacts(patient_id, workflow_id))
                    if artifact.review_packet is not None
                ),
                None,
            )
            return WorkflowView(
                state=WorkflowState.model_validate(row.state_json),
                review=ReviewRequest.model_validate(row.review_json) if row.review_json else None,
                verification=VerificationReport.model_validate(row.verification_json)
                if row.verification_json
                else None,
                review_packet=packet,
            )

    def traces(self, patient_id: UUID, workflow_id: UUID) -> list[ExecutionTrace]:
        with Session(self.engine) as session:
            self._record(session, patient_id, workflow_id)
            return [
                ExecutionTrace.model_validate(row.trace_json)
                for row in session.scalars(
                    select(WorkflowTraceRecord)
                    .where(WorkflowTraceRecord.workflow_id == str(workflow_id))
                    .order_by(WorkflowTraceRecord.sequence)
                )
            ]
