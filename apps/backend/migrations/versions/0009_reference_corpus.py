"""Versioned reference packages and source-attributed concept catalogs."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0009_reference_corpus"
down_revision = "0008_local_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reference_corpora",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column("corpus_id", sa.String(128), nullable=False),
        sa.Column("corpus_version", sa.String(128), nullable=False),
        sa.Column("manifest_json", sa.JSON(), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("data_sha256", sa.String(64), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("corpus_id", "corpus_version", name="uq_reference_corpus_version"),
    )
    op.create_table(
        "reference_concepts",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column(
            "corpus_key",
            sa.String(36),
            sa.ForeignKey("reference_corpora.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source_id", sa.String(128), nullable=False),
        sa.Column(
            "document_id",
            sa.String(36),
            sa.ForeignKey("reference_documents.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("record_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("corpus_key", "source_id", name="uq_reference_concept_source"),
    )
    op.create_table(
        "reference_relationships",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column(
            "corpus_key",
            sa.String(36),
            sa.ForeignKey("reference_corpora.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source_id", sa.String(128), nullable=False),
        sa.Column(
            "source_concept_id",
            sa.String(36),
            sa.ForeignKey("reference_concepts.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "target_concept_id",
            sa.String(36),
            sa.ForeignKey("reference_concepts.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            sa.String(36),
            sa.ForeignKey("reference_documents.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("record_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint("corpus_key", "source_id", name="uq_reference_relation_source"),
    )
    for table in ("reference_concepts", "reference_relationships"):
        op.create_index(f"ix_{table}_corpus_key", table, ["corpus_key"])


def downgrade() -> None:
    for table in ("reference_relationships", "reference_concepts", "reference_corpora"):
        op.drop_table(table)
