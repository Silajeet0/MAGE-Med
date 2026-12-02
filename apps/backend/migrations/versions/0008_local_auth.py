"""Local accounts, expiring hashed tokens and append-only access audit."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0008_local_auth"
down_revision = "0007_agent_harness"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "local_users",
        sa.Column("user_id", sa.String(36), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("patient_ids", sa.JSON(), nullable=False),
        sa.Column("disabled", sa.Boolean(), nullable=False),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("blocked_until", sa.Integer(), nullable=False),
    )
    op.create_table(
        "local_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("local_users.user_id"), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
    )
    op.create_table(
        "access_audit",
        sa.Column("event_id", sa.String(36), primary_key=True),
        sa.Column("event_json", sa.JSON(), nullable=False),
    )
    for action in ("UPDATE", "DELETE"):
        op.execute(
            sa.text(
                f"CREATE TRIGGER access_audit_no_{action.lower()} BEFORE {action} "
                "ON access_audit BEGIN SELECT RAISE(ABORT, 'audit immutable'); END"
            )
        )


def downgrade() -> None:
    op.drop_table("access_audit")
    op.drop_table("local_tokens")
    op.drop_table("local_users")
