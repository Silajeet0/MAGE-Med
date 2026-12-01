"""Persist bounded workflows, separate artifacts and immutable trace events."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_agent_harness"
down_revision: str | None = "0006_embeddings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "harness_workflows",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column(
            "patient_id",
            sa.String(36),
            sa.ForeignKey("patients.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.String(96), nullable=False),
        sa.Column("idempotency_key", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("verification_json", sa.JSON()),
        sa.Column("review_json", sa.JSON()),
        sa.UniqueConstraint("patient_id", "actor_id", "idempotency_key", name="uq_harness_request"),
        sa.CheckConstraint("revision >= 0", name="ck_harness_revision"),
        sa.CheckConstraint(
            "status IN ('PENDING','RUNNING','VERIFYING','AWAITING_REVIEW',"
            "'COMPLETED','FAILED','CANCELLED')",
            name="ck_harness_status",
        ),
    )
    op.create_index("ix_harness_workflows_patient_id", "harness_workflows", ["patient_id"])
    for name, column in (("harness_artifacts", "artifact_json"), ("harness_traces", "trace_json")):
        op.create_table(
            name,
            sa.Column(
                "workflow_id",
                sa.String(36),
                sa.ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"),
                primary_key=True,
            ),
            sa.Column("sequence", sa.Integer(), primary_key=True),
            sa.Column(column, sa.JSON(), nullable=False),
        )
        for action in ("UPDATE", "DELETE"):
            op.execute(
                sa.text(
                    f"CREATE TRIGGER {name}_no_{action.lower()} BEFORE {action} ON {name} "
                    "BEGIN SELECT RAISE(ABORT, 'harness artifacts and traces are immutable'); END"
                )
            )


def downgrade() -> None:
    op.drop_table("harness_traces")
    op.drop_table("harness_artifacts")
    op.drop_table("harness_workflows")
