"""Version note chunk transformations and retain original source offsets.

Revision ID: 0005_text_structure
Revises: 0004_clinical_text
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_text_structure"
down_revision: str | None = "0004_clinical_text"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Legacy chunks keep their IDs/text and honestly lack original-source offsets.
    op.add_column(
        "clinical_note_chunks",
        sa.Column(
            "chunker_version",
            sa.String(64),
            nullable=False,
            server_default="legacy-characters-1",
        ),
    )
    op.add_column("clinical_note_chunks", sa.Column("original_start_offset", sa.Integer()))
    op.add_column("clinical_note_chunks", sa.Column("original_end_offset", sa.Integer()))


def downgrade() -> None:
    with op.batch_alter_table("clinical_note_chunks") as batch:
        batch.drop_column("original_end_offset")
        batch.drop_column("original_start_offset")
        batch.drop_column("chunker_version")
