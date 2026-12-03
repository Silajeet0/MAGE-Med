"""Bounded patient-scoped SQLite source snapshots for deterministic retrieval."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID, uuid5

from mage_med_contracts import DataModality
from mage_med_contracts.retrieval import RetrievalRequest, RetrievalSource, RetrievedEvidence
from mage_med_retrieval.embedding import canonical_json, sha256
from mage_med_retrieval.fusion import in_time_window
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.persistence.models import (
    AllergyRecord,
    ClinicalNoteChunkRecord,
    ClinicalNoteRecord,
    ConditionRecord,
    EncounterRecord,
    ImportManifestRecord,
    MedicationRequestRecord,
    ObservationRecord,
    PatientRecord,
    SourceArtifactRecord,
)

NAMESPACE = UUID("30257f11-0f94-4bbb-a307-4e9c2b1be39a")
MODELS: tuple[tuple[type[Any], str], ...] = (
    (EncounterRecord, "encounter"),
    (ConditionRecord, "condition"),
    (ObservationRecord, "observation"),
    (MedicationRequestRecord, "medication_request"),
    (AllergyRecord, "allergy"),
    (ClinicalNoteRecord, "clinical_note"),
)


class RetrievalInputError(ValueError):
    """The bounded retrieval request cannot be processed."""


class RetrievalSourceError(RuntimeError):
    """A canonical source or snapshot cannot be verified."""


def normal(value: Any) -> Any:
    if hasattr(value, "to_native"):
        value = value.to_native()
    if isinstance(value, datetime):
        aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return aware.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID)):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: normal(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [normal(item) for item in value]
    return value


def aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(normal(value))


@dataclass(frozen=True)
class PatientSnapshot:
    patient_id: UUID
    evidence: dict[UUID, RetrievedEvidence]
    fingerprint: str

    def eligible(self, request: RetrievalRequest) -> dict[UUID, RetrievedEvidence]:
        return {
            key: item
            for key, item in self.evidence.items()
            if (
                request.encounter_id is None
                or item.encounter_id == request.encounter_id
                or item.source.record_id == request.encounter_id
            )
            and in_time_window(item.timestamp, request)
        }


@secured_service
class RetrievalStore:
    def __init__(self, engine: Engine, *, max_records: int = 2048) -> None:
        self.engine = engine
        self.max_records = max_records

    def snapshot(self, patient_id: UUID, encounter_id: UUID | None = None) -> PatientSnapshot:
        with self.engine.connect() as connection:
            # Explicit read transaction gives all queries one SQLite snapshot.
            connection.exec_driver_sql("BEGIN")
            with Session(bind=connection) as session:
                # SQLAlchemy's identity map is weak: retain provenance/encounter
                # objects for this read transaction so repeated lookups issue no
                # additional SQL. Never retain them across requests or patients.
                retained: list[Any] = []
                patient = session.get(PatientRecord, str(patient_id))
                if patient is None:
                    raise ClinicalDataNotFound("patient was not found")
                if encounter_id:
                    encounter = session.get(EncounterRecord, str(encounter_id))
                    if encounter is None or encounter.patient_id != str(patient_id):
                        raise ClinicalDataNotFound("encounter is outside patient scope")
                evidence: dict[UUID, RetrievedEvidence] = {}
                notes: dict[str, ClinicalNoteRecord] = {}
                source_stamps: list[Any] = []
                total = 0
                for model, kind in MODELS:
                    clause = model.patient_id == str(patient_id)
                    count = (
                        session.scalar(select(func.count()).select_from(model).where(clause)) or 0
                    )
                    total += count
                    if total > self.max_records:
                        raise RetrievalInputError(
                            "patient source count exceeds configured scan limit"
                        )
                    records = session.scalars(
                        select(model).where(clause).order_by(model.internal_id)
                    ).all()
                    for record in records:
                        if getattr(record, "encounter_id", None):
                            owner = session.get(EncounterRecord, record.encounter_id)
                            if owner is None or owner.patient_id != str(patient_id):
                                raise RetrievalSourceError(
                                    "canonical encounter linkage is inconsistent"
                                )
                            retained.append(owner)
                        payload = {
                            column.name: normal(getattr(record, column.name))
                            for column in record.__table__.columns
                        }
                        source_stamps.append(payload)
                        source = self._source(
                            session, record, kind, patient_id, payload, retained=retained
                        )
                        source_stamps.append(source.model_dump(mode="json"))
                        if isinstance(record, ClinicalNoteRecord):
                            notes[record.internal_id] = record
                            continue
                        item = self._evidence(record, kind, patient_id, source, payload=payload)
                        evidence[item.evidence_id] = item
                chunk_query = (
                    select(ClinicalNoteChunkRecord)
                    .join(ClinicalNoteRecord)
                    .where(ClinicalNoteRecord.patient_id == str(patient_id))
                )
                chunks = session.scalars(
                    chunk_query.order_by(ClinicalNoteChunkRecord.internal_id).limit(
                        self.max_records + 1
                    )
                ).all()
                if total + len(chunks) > self.max_records:
                    raise RetrievalInputError("patient source count exceeds configured scan limit")
                for chunk in chunks:
                    note = notes[chunk.note_id]
                    if (
                        note.text[chunk.start_offset : chunk.end_offset] != chunk.text
                        or sha256(chunk.text.encode()) != chunk.sha256
                    ):
                        raise RetrievalSourceError("note chunk hash/offset verification failed")
                    source = self._source(
                        session, note, "clinical_note_chunk", patient_id, {}, retained=retained
                    )
                    source = source.model_copy(
                        update={
                            "record_id": UUID(chunk.internal_id),
                            "chunk_id": UUID(chunk.internal_id),
                            "document_id": UUID(note.internal_id),
                            "content_sha256": chunk.sha256,
                            "content_href": (
                                f"/api/v1/patients/{patient_id}/notes/{note.internal_id}"
                                f"/chunks/{chunk.internal_id}"
                            ),
                            "start_offset": chunk.start_offset,
                            "end_offset": chunk.end_offset,
                            "original_start_offset": chunk.original_start_offset,
                            "original_end_offset": chunk.original_end_offset,
                            "chunker_version": chunk.chunker_version,
                            "section": chunk.section,
                        }
                    )
                    item = self._evidence(
                        note, "clinical_note_chunk", patient_id, source, text=chunk.text
                    )
                    evidence[item.evidence_id] = item
                stamp = {
                    "patient": str(patient_id),
                    "sources": source_stamps,
                    "evidence": [
                        item.model_dump(mode="json")
                        for _, item in sorted(evidence.items(), key=lambda pair: str(pair[0]))
                    ],
                }
                return PatientSnapshot(patient_id, evidence, sha256(canonical_json(stamp)))

    @staticmethod
    def _source(
        session: Session,
        record: Any,
        kind: str,
        patient_id: UUID,
        payload: dict[str, Any],
        *,
        retained: list[Any] | None = None,
    ) -> RetrievalSource:
        artifact = session.get(SourceArtifactRecord, record.source_artifact_id)
        manifest = session.get(ImportManifestRecord, record.import_manifest_id)
        if (
            artifact is None
            or manifest is None
            or record.source_artifact_id not in manifest.source_artifact_ids
        ):
            raise RetrievalSourceError("canonical source provenance cannot be resolved")
        if bool(record.provenance["synthetic"]) != artifact.synthetic:
            raise RetrievalSourceError("source synthetic declaration is inconsistent")
        if retained is not None:
            retained.extend((artifact, manifest))
        href = f"/api/v1/sources/{artifact.internal_id}?patient_id={patient_id}"
        return RetrievalSource(
            record_id=UUID(record.internal_id),
            record_type=kind,
            source_artifact_id=UUID(artifact.internal_id),
            source_locator=record.source_locator,
            artifact_sha256=artifact.sha256,
            content_sha256=sha256(canonical_json(payload)),
            resource_type=record.source_resource_type,
            resource_id=record.source_resource_id,
            import_manifest_id=UUID(manifest.internal_id),
            dataset_id=manifest.dataset_id,
            dataset_version=manifest.dataset_version,
            provenance_href=href,
            content_href=href,
        )

    @staticmethod
    def _evidence(
        record: Any,
        kind: str,
        patient_id: UUID,
        source: RetrievalSource,
        *,
        payload: dict[str, Any] | None = None,
        text: str | None = None,
    ) -> RetrievedEvidence:
        event = record.event_time or record.event_date
        if isinstance(record, ClinicalNoteRecord):
            event = record.authored_at or event
        if isinstance(event, datetime):
            event = aware(event)
        imported = aware(record.imported_at)
        assert imported is not None
        return RetrievedEvidence(
            evidence_id=uuid5(NAMESPACE, f"{patient_id}:{kind}:{source.record_id}"),
            patient_id=patient_id,
            encounter_id=UUID(record.encounter_id)
            if getattr(record, "encounter_id", None)
            else None,
            content=text,
            structured_fact=payload,
            source=source,
            modality=DataModality.UNSTRUCTURED_CLINICAL_TEXT
            if text is not None
            else DataModality.STRUCTURED_CLINICAL_DATA,
            timestamp=event,
            timestamp_basis="clinical_event_time" if event else "unknown",
            recorded_time=aware(record.recorded_time),
            imported_at=imported,
            assertion_type=record.assertion_type,
            synthetic=bool(record.provenance["synthetic"]),
        )
