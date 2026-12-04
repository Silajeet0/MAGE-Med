"""SQLAlchemy persistence models for the canonical clinical contracts."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from mage_med_contracts import (
    AssertionLifecycleStatus,
    AssertionType,
    DataModality,
    ImportStatus,
    NoteContentOrigin,
    NoteType,
    ResourceImportStatus,
    SourceFormat,
    VerificationStatus,
)
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _string_enum(enum_type: type[Any], name: str) -> Enum:
    return Enum(
        enum_type,
        values_callable=lambda members: [member.value for member in members],
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
    )


class Base(DeclarativeBase):
    """Declarative metadata used by Alembic and persistence tests."""


class WorkflowRecord(Base):
    """Operational control metadata, separate from confirmed clinical tables."""

    __tablename__ = "harness_workflows"
    __table_args__ = (
        UniqueConstraint("patient_id", "actor_id", "idempotency_key", name="uq_harness_request"),
        CheckConstraint("revision >= 0", name="ck_harness_revision"),
        CheckConstraint(
            "status IN ('PENDING','RUNNING','VERIFYING','AWAITING_REVIEW',"
            "'COMPLETED','FAILED','CANCELLED')",
            name="ck_harness_status",
        ),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        ForeignKey("patients.internal_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(96), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(36), nullable=False)
    revision: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    state_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    verification_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    review_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class WorkflowArtifactRecord(Base):
    """Pending extracted/model artifacts; review never promotes them into records."""

    __tablename__ = "harness_artifacts"
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"), primary_key=True
    )
    sequence: Mapped[int] = mapped_column(primary_key=True)
    artifact_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class WorkflowTraceRecord(Base):
    """Append-only, content-free event ledger with monotone per-run sequence."""

    __tablename__ = "harness_traces"
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"), primary_key=True
    )
    sequence: Mapped[int] = mapped_column(primary_key=True)
    trace_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class SourceArtifactRecord(Base):
    """Immutable original file/resource payload."""

    __tablename__ = "source_artifacts"

    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    modality: Mapped[DataModality] = mapped_column(
        _string_enum(DataModality, "data_modality"), nullable=False
    )
    source_format: Mapped[SourceFormat] = mapped_column(
        _string_enum(SourceFormat, "source_format"), nullable=False
    )
    source_locator: Mapped[str] = mapped_column(String(2048), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(512))
    media_type: Mapped[str] = mapped_column(String(256), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    raw_content: Mapped[dict[str, Any] | list[Any] | str] = mapped_column(JSON, nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)


class ImportManifestRecord(Base):
    """Persistence representation of a deterministic import attempt."""

    __tablename__ = "import_manifests"
    __table_args__ = (
        UniqueConstraint("dataset_id", "dataset_version", "internal_id", name="uq_import_run"),
        UniqueConstraint("primary_source_artifact_id", name="uq_import_manifest_primary_artifact"),
    )

    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    dataset_id: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    dataset_version: Mapped[str] = mapped_column(String(128), nullable=False)
    source_format: Mapped[SourceFormat] = mapped_column(
        _string_enum(SourceFormat, "manifest_source_format"), nullable=False
    )
    status: Mapped[ImportStatus] = mapped_column(
        _string_enum(ImportStatus, "import_status"), nullable=False
    )
    source_artifact_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    importer_name: Mapped[str] = mapped_column(String(128), nullable=False)
    importer_version: Mapped[str] = mapped_column(String(32), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    seed: Mapped[int | None]
    record_counts: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    errors: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    primary_source_artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("source_artifacts.internal_id", ondelete="RESTRICT"),
        index=True,
    )
    validation_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    resource_outcomes: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class SourceResourceMappingRecord(Base):
    """Current source-to-normalized identity map with original resource JSON."""

    __tablename__ = "source_resource_mappings"

    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_key: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True)
    source_artifact_id: Mapped[str] = mapped_column(
        ForeignKey("source_artifacts.internal_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    import_manifest_id: Mapped[str] = mapped_column(
        ForeignKey("import_manifests.internal_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    resource_type: Mapped[str | None] = mapped_column(String(128), index=True)
    resource_id: Mapped[str | None] = mapped_column(String(256))
    full_url: Mapped[str | None] = mapped_column(String(2048), index=True)
    normalized_type: Mapped[str | None] = mapped_column(String(128))
    normalized_id: Mapped[str | None] = mapped_column(String(36), index=True)
    outcome_status: Mapped[ResourceImportStatus] = mapped_column(
        _string_enum(ResourceImportStatus, "resource_import_status"), nullable=False
    )
    issues: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    original_resource: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ClinicalFactRecord(Base):
    """Abstract columns shared by all normalized clinical fact tables."""

    __abstract__ = True

    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    modality: Mapped[DataModality] = mapped_column(
        _string_enum(DataModality, "fact_data_modality"), nullable=False
    )
    source_artifact_id: Mapped[str] = mapped_column(
        ForeignKey("source_artifacts.internal_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    import_manifest_id: Mapped[str] = mapped_column(
        ForeignKey("import_manifests.internal_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_locator: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_resource_type: Mapped[str | None] = mapped_column(String(128))
    source_resource_id: Mapped[str | None] = mapped_column(String(256))
    event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    event_date: Mapped[date | None] = mapped_column(Date)
    recorded_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    assertion_type: Mapped[AssertionType] = mapped_column(
        _string_enum(AssertionType, "assertion_type"), nullable=False
    )
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class PatientRecord(ClinicalFactRecord):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint(
            "source_artifact_id",
            "source_resource_type",
            "source_resource_id",
            name="uq_patient_source_resource",
        ),
    )

    identifiers: Mapped[list[dict[str, str | None]]] = mapped_column(JSON, nullable=False)
    family_name: Mapped[str | None] = mapped_column(String(256))
    given_names: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    birth_date: Mapped[date | None] = mapped_column(Date)
    administrative_gender: Mapped[str | None] = mapped_column(String(64))
    active: Mapped[bool | None] = mapped_column(Boolean)


class EncounterRecord(ClinicalFactRecord):
    __tablename__ = "encounters"
    __table_args__ = (
        UniqueConstraint(
            "source_artifact_id",
            "source_resource_type",
            "source_resource_id",
            name="uq_encounter_source_resource",
        ),
    )

    patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.internal_id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    class_code: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    encounter_type: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PatientEncounterFactRecord(ClinicalFactRecord):
    """Abstract fact that can link to patient and encounter context."""

    __abstract__ = True

    patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.internal_id", ondelete="RESTRICT"), index=True
    )
    encounter_id: Mapped[str | None] = mapped_column(
        ForeignKey("encounters.internal_id", ondelete="RESTRICT"), index=True
    )


class ConditionRecord(PatientEncounterFactRecord):
    __tablename__ = "conditions"

    code: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    clinical_status: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    verification_status: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    onset_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    onset_date: Mapped[date | None] = mapped_column(Date)
    abatement_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    abatement_date: Mapped[date | None] = mapped_column(Date)


class ObservationRecord(PatientEncounterFactRecord):
    __tablename__ = "observations"

    code: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    value_quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    value_unit: Mapped[str | None] = mapped_column(String(128))
    value_unit_system: Mapped[str | None] = mapped_column(String(512))
    value_unit_code: Mapped[str | None] = mapped_column(String(128))
    value_text: Mapped[str | None] = mapped_column(Text)
    data_absent_reason: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    reference_range: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class MedicationRequestRecord(PatientEncounterFactRecord):
    __tablename__ = "medication_requests"

    medication: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    intent: Mapped[str] = mapped_column(String(64), nullable=False)
    authored_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dosage_text: Mapped[str | None] = mapped_column(Text)


class AllergyRecord(PatientEncounterFactRecord):
    __tablename__ = "allergies"

    substance: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    clinical_status: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    verification_status: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    allergy_type: Mapped[str | None] = mapped_column(String(64))
    categories: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    criticality: Mapped[str | None] = mapped_column(String(64))
    reactions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)


class ClinicalNoteRecord(PatientEncounterFactRecord):
    __tablename__ = "clinical_notes"

    note_type: Mapped[NoteType] = mapped_column(
        _string_enum(NoteType, "clinical_note_type"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(512))
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    authored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    author_reference: Mapped[str | None] = mapped_column(String(512))
    source_label: Mapped[str | None] = mapped_column(String(512))
    content_origin: Mapped[NoteContentOrigin] = mapped_column(
        _string_enum(NoteContentOrigin, "clinical_note_content_origin"), nullable=False
    )


class ClinicalNoteChunkRecord(Base):
    """Exact cleaned-text span for deterministic note retrieval."""

    __tablename__ = "clinical_note_chunks"
    __table_args__ = (
        UniqueConstraint("note_id", "chunk_index", name="uq_note_chunk_index"),
        CheckConstraint("start_offset >= 0", name="ck_note_chunk_start"),
        CheckConstraint("end_offset > start_offset", name="ck_note_chunk_offsets"),
    )

    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16), nullable=False)
    note_id: Mapped[str] = mapped_column(
        ForeignKey("clinical_notes.internal_id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    start_offset: Mapped[int] = mapped_column(nullable=False)
    end_offset: Mapped[int] = mapped_column(nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    section: Mapped[str | None] = mapped_column(String(256))
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    chunker_version: Mapped[str] = mapped_column(String(64), nullable=False)
    original_start_offset: Mapped[int | None] = mapped_column()
    original_end_offset: Mapped[int | None] = mapped_column()


class ClinicalAssertionRecord(PatientEncounterFactRecord):
    __tablename__ = "clinical_assertions"

    subject_record_type: Mapped[str] = mapped_column(String(128), nullable=False)
    subject_record_id: Mapped[str] = mapped_column(String(36), nullable=False)
    predicate: Mapped[str] = mapped_column(String(256), nullable=False)
    value: Mapped[str | int | float | bool] = mapped_column(JSON, nullable=False)
    lifecycle_status: Mapped[AssertionLifecycleStatus | None] = mapped_column(
        _string_enum(AssertionLifecycleStatus, "assertion_lifecycle_status")
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        _string_enum(VerificationStatus, "assertion_verification_status"), nullable=False
    )
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))


class ReferenceDocumentRecord(Base):
    """Explicitly supplied reference corpus; never populated from patient notes."""

    __tablename__ = "reference_documents"
    __table_args__ = (
        UniqueConstraint(
            "corpus_id", "corpus_version", "source_id", name="uq_reference_document_source"
        ),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    corpus_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    corpus_version: Mapped[str] = mapped_column(String(128), nullable=False)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReferenceCorpusRecord(Base):
    """Immutable accepted package metadata, separate from patient import tables."""

    __tablename__ = "reference_corpora"
    __table_args__ = (
        UniqueConstraint("corpus_id", "corpus_version", name="uq_reference_corpus_version"),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    corpus_id: Mapped[str] = mapped_column(String(128), nullable=False)
    corpus_version: Mapped[str] = mapped_column(String(128), nullable=False)
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    data_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReferenceConceptRecord(Base):
    __tablename__ = "reference_concepts"
    __table_args__ = (
        UniqueConstraint("corpus_key", "source_id", name="uq_reference_concept_source"),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    corpus_key: Mapped[str] = mapped_column(
        ForeignKey("reference_corpora.internal_id", ondelete="RESTRICT"), index=True
    )
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("reference_documents.internal_id", ondelete="RESTRICT")
    )
    record_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class ReferenceRelationshipRecord(Base):
    __tablename__ = "reference_relationships"
    __table_args__ = (
        UniqueConstraint("corpus_key", "source_id", name="uq_reference_relation_source"),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    corpus_key: Mapped[str] = mapped_column(
        ForeignKey("reference_corpora.internal_id", ondelete="RESTRICT"), index=True
    )
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_concept_id: Mapped[str] = mapped_column(
        ForeignKey("reference_concepts.internal_id", ondelete="RESTRICT")
    )
    target_concept_id: Mapped[str] = mapped_column(
        ForeignKey("reference_concepts.internal_id", ondelete="RESTRICT")
    )
    document_id: Mapped[str] = mapped_column(
        ForeignKey("reference_documents.internal_id", ondelete="RESTRICT")
    )
    record_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class ReferenceChunkRecord(Base):
    __tablename__ = "reference_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_reference_chunk_index"),
    )
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("reference_documents.internal_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    start_offset: Mapped[int] = mapped_column(nullable=False)
    end_offset: Mapped[int] = mapped_column(nullable=False)
    original_start_offset: Mapped[int] = mapped_column(nullable=False)
    original_end_offset: Mapped[int] = mapped_column(nullable=False)
    section: Mapped[str | None] = mapped_column(String(256))
    chunker_version: Mapped[str] = mapped_column(String(64), nullable=False)


class EmbeddingIndexRecord(Base):
    """Trusted index identity/checksums and exact source-to-vector ordinal mapping."""

    __tablename__ = "embedding_indexes"
    internal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    build_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    scope_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(
        ForeignKey("patients.internal_id", ondelete="RESTRICT")
    )
    manifest_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


for table_name in (
    "patients",
    "encounters",
    "conditions",
    "observations",
    "medication_requests",
    "allergies",
    "clinical_notes",
    "clinical_assertions",
):
    table = Base.metadata.tables[table_name]
    Index(
        f"ix_{table_name}_source_resource", table.c.source_resource_type, table.c.source_resource_id
    )


@event.listens_for(SourceArtifactRecord, "before_update")
def _prevent_source_artifact_update(*_: object) -> None:
    raise ValueError("source artifacts are immutable; create a new artifact instead")


class LocalUserRecord(Base):
    __tablename__ = "local_users"
    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    patient_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    disabled: Mapped[bool] = mapped_column(default=False, nullable=False)
    failures: Mapped[int] = mapped_column(default=0, nullable=False)
    blocked_until: Mapped[int] = mapped_column(default=0, nullable=False)


class LocalTokenRecord(Base):
    __tablename__ = "local_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("local_users.user_id"), nullable=False)
    expires_at: Mapped[int] = mapped_column(nullable=False)


class AccessAuditRecord(Base):
    __tablename__ = "access_audit"
    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class WorkflowTrackingRecord(Base):
    """Durable delivery state; clinical content stays in existing restricted records."""

    __tablename__ = "workflow_tracking"
    workflow_id: Mapped[str] = mapped_column(
        ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"), primary_key=True
    )
    revision: Mapped[int] = mapped_column(nullable=False)
    exported_revision: Mapped[int] = mapped_column(nullable=False, default=-1)
    attempted_revision: Mapped[int] = mapped_column(nullable=False, default=-1)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    error_category: Mapped[str | None] = mapped_column(String(64))
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    runs_json: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)


class WorkflowRequestRecord(Base):
    """Opaque server request IDs, never caller-supplied strings or raw paths."""

    __tablename__ = "workflow_requests"
    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workflow_id: Mapped[str | None] = mapped_column(
        ForeignKey("harness_workflows.internal_id", ondelete="RESTRICT"), index=True
    )
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    stage: Mapped[str] = mapped_column(String(24), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
    http_status: Mapped[int] = mapped_column(nullable=False)
