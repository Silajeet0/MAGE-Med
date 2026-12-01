"""Store isolated reference documents and trusted embedding/index manifests.

Revision ID: 0006_embeddings
Revises: 0005_text_structure
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_embeddings"
down_revision: str | None = "0005_text_structure"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reference_documents",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column("corpus_id", sa.String(128), nullable=False),
        sa.Column("corpus_version", sa.String(128), nullable=False),
        sa.Column("source_id", sa.String(128), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "corpus_id", "corpus_version", "source_id", name="uq_reference_document_source"
        ),
    )
    op.create_index("ix_reference_documents_corpus_id", "reference_documents", ["corpus_id"])
    op.create_table(
        "reference_chunks",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column(
            "document_id",
            sa.String(36),
            sa.ForeignKey("reference_documents.internal_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("original_start_offset", sa.Integer(), nullable=False),
        sa.Column("original_end_offset", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(256)),
        sa.Column("chunker_version", sa.String(64), nullable=False),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_reference_chunk_index"),
    )
    op.create_index("ix_reference_chunks_document_id", "reference_chunks", ["document_id"])
    op.create_table(
        "embedding_indexes",
        sa.Column("internal_id", sa.String(36), primary_key=True),
        sa.Column("build_key", sa.String(64), nullable=False, unique=True),
        sa.Column("scope_key", sa.String(64), nullable=False),
        sa.Column(
            "patient_id", sa.String(36), sa.ForeignKey("patients.internal_id", ondelete="RESTRICT")
        ),
        sa.Column("manifest_json", sa.JSON(), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_embedding_indexes_scope_key", "embedding_indexes", ["scope_key"])


def downgrade() -> None:
    op.drop_table("embedding_indexes")
    op.drop_table("reference_chunks")
    op.drop_table("reference_documents")
