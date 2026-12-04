"""Persist request correlation and bounded local tracking delivery state."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0010_workflow_tracking"
down_revision = "0009_reference_corpus"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workflow_tracking",
        sa.Column(
            "workflow_id",
            sa.String(36),
            sa.ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("exported_revision", sa.Integer(), nullable=False),
        sa.Column("attempted_revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("error_category", sa.String(64)),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("runs_json", sa.JSON(), nullable=False),
    )
    op.create_table(
        "workflow_requests",
        sa.Column("request_id", sa.String(36), primary_key=True),
        sa.Column(
            "workflow_id",
            sa.String(36),
            sa.ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"),
        ),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("stage", sa.String(24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=False),
    )
    op.create_index("ix_workflow_requests_workflow_id", "workflow_requests", ["workflow_id"])
    op.create_index("ix_workflow_requests_started_at", "workflow_requests", ["started_at"])


def downgrade() -> None:
    op.drop_table("workflow_requests")
    op.drop_table("workflow_tracking")
