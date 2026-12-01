import hashlib
import json
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.importing import FhirImportService
from mage_med_backend.importing.text_service import ClinicalTextService, TextImportRejected
from mage_med_backend.persistence import (
    ClinicalNoteChunkRecord,
    ClinicalNoteRecord,
    EncounterRecord,
    ImportManifestRecord,
    PatientRecord,
    SourceArtifactRecord,
)
from mage_med_contracts import NoteContentOrigin, SourceFormat, TextNoteImportStatus
from sqlalchemy import func, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[3]
FHIR_FIXTURE = ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"
TEXT_FIXTURE = ROOT / "data/synthetic/clinical_text/synthetic_notes.json"


def _services(tmp_path: Path, attachment_root: Path | None = None):
    database_path = tmp_path / "clinical-text.db"
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path}")
    command.upgrade(config, "head")
    engine = create_sqlite_engine(f"sqlite:///{database_path}")
    fhir = FhirImportService(
        engine,
        max_bytes=1024 * 1024,
        text_import_root=attachment_root,
        max_note_bytes=4096,
        chunk_characters=96,
        chunk_overlap=12,
    )
    text = ClinicalTextService(
        engine,
        max_upload_bytes=1024 * 1024,
        max_note_bytes=4096,
        max_notes=100,
        chunk_characters=96,
        chunk_overlap=12,
    )
    return fhir, text, engine


def _import_structured(fhir: FhirImportService) -> None:
    fhir.import_bytes(
        FHIR_FIXTURE.read_bytes(),
        original_filename=FHIR_FIXTURE.name,
        source_locator="fixture://synthetic_patient_bundle.json",
        dataset_id="mage-med-synthetic-r4",
        synthetic_seed=20261123,
    )


def _linked_payload(engine) -> bytes:
    payload = json.loads(TEXT_FIXTURE.read_text(encoding="utf-8"))
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        encounter = session.scalar(select(EncounterRecord))
        assert patient is not None and encounter is not None
        for note in payload["notes"]:
            note["patient_id"] = patient.internal_id
            if note.get("encounter_id"):
                note["encounter_id"] = encounter.internal_id
    return json.dumps(payload, sort_keys=True).encode()


def test_retrieve_linked_structured_records_notes_and_exact_chunks(tmp_path: Path) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    report = text.import_bytes(
        _linked_payload(engine),
        source_format=SourceFormat.JSON,
        original_filename=TEXT_FIXTURE.name,
        source_locator="fixture://synthetic_notes.json",
        dataset_id="mage-med-synthetic-clinical-text",
        dataset_version="1.0.0",
        synthetic=True,
        synthetic_seed=20261123,
    )
    assert report.record_counts == {"imported": 4}
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        assert patient is not None
        patient_id = patient.internal_id
    context = text.get_patient_context(__import__("uuid").UUID(patient_id))
    assert {item.record_type for item in context.structured_records} >= {
        "patient",
        "encounter",
        "condition",
        "observation",
        "medication_request",
        "allergy",
    }
    assert len(context.notes) == 5  # Four direct notes plus embedded FHIR text.
    direct_notes = [
        note for note in context.notes if note.content_origin is NoteContentOrigin.DIRECT_FILE
    ]
    assert len(direct_notes) == 4
    assert all(note.synthetic for note in context.notes)
    combined = "\n".join(note.text for note in direct_notes)
    assert "INTENTIONAL CONFLICT" in combined
    assert "NEGATION TEST" in combined
    assert "OUTDATED TEST DATA" in combined
    for note in context.notes:
        for chunk in note.chunks:
            assert note.text[chunk.start_offset : chunk.end_offset] == chunk.text
            assert hashlib.sha256(chunk.text.encode()).hexdigest() == chunk.sha256
    engine.dispose()


@pytest.mark.parametrize(
    "reference",
    [
        {},
        {"patient_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},
        {"encounter_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"},
    ],
)
def test_missing_references_require_explicit_unlinked_import(tmp_path: Path, reference) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    payload = {"id": "missing-reference", "text": "SYNTHETIC orphan note.", **reference}
    arguments = dict(
        source_format=SourceFormat.JSON,
        original_filename="orphan.json",
        source_locator="fixture://orphan.json",
        synthetic=True,
        synthetic_seed=20261123,
    )
    with pytest.raises(TextImportRejected, match="allow_unlinked"):
        text.import_bytes(json.dumps(payload).encode(), **arguments)
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ClinicalNoteRecord)) == 1
        assert session.scalar(select(func.count()).select_from(ImportManifestRecord)) == 1
    result = text.import_bytes(json.dumps(payload).encode(), allow_unlinked=True, **arguments)
    assert result.notes[0].status is TextNoteImportStatus.UNLINKED
    assert result.notes[0].unlinked_authorized is True
    assert result.notes[0].requested_patient_id == reference.get("patient_id")
    assert result.notes[0].requested_encounter_id == reference.get("encounter_id")
    assert result.notes[0].patient_id is None and result.notes[0].encounter_id is None
    # A prior unlinked import cannot bypass stricter linkage on replay.
    with pytest.raises(TextImportRejected, match="allow_unlinked"):
        text.import_bytes(json.dumps(payload).encode(), **arguments)
    engine.dispose()


@pytest.mark.parametrize(
    "source_format, content",
    [
        (SourceFormat.TXT, b""),
        (SourceFormat.TXT, b"  \r\n\t"),
        (SourceFormat.JSON, b'{"id":"empty","text":" "}'),
        (SourceFormat.JSON, b"[]"),
        (SourceFormat.CSV, b"id,text\n"),
        (SourceFormat.CSV, b"id,text\nempty,\n"),
    ],
)
def test_empty_documents_never_create_artifacts(tmp_path: Path, source_format, content) -> None:
    _, text, engine = _services(tmp_path)
    with pytest.raises(TextImportRejected):
        text.import_bytes(
            content,
            source_format=source_format,
            original_filename="empty.txt",
            source_locator="fixture://empty",
            allow_unlinked=True,
        )
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(SourceArtifactRecord)) == 0
    engine.dispose()


def test_one_bad_reference_rolls_back_a_whole_multi_note_import(tmp_path: Path) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    payload = json.loads(_linked_payload(engine))
    payload["notes"][-1]["patient_id"] = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    with pytest.raises(TextImportRejected, match="allow_unlinked"):
        text.import_bytes(
            json.dumps(payload).encode(),
            source_format=SourceFormat.JSON,
            original_filename="mixed.json",
            source_locator="fixture://mixed",
            synthetic=True,
            synthetic_seed=20261123,
        )
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ClinicalNoteRecord)) == 1
        assert session.scalar(select(func.count()).select_from(SourceArtifactRecord)) == 1
    engine.dispose()


def test_same_bytes_with_different_linkage_or_dataset_do_not_replay_wrong_note(
    tmp_path: Path,
) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        assert patient is not None
        patient_id = patient.internal_id
    arguments = dict(
        source_format=SourceFormat.TXT,
        original_filename="note.txt",
        source_locator="fixture://note.txt",
        synthetic=True,
        synthetic_seed=20261123,
    )
    content = b"SYNTHETIC identical text with explicit import metadata."
    first = text.import_bytes(
        content, txt_defaults={"id": "stable", "patient_id": patient_id}, **arguments
    )
    replay = text.import_bytes(
        content, txt_defaults={"id": "stable", "patient_id": patient_id}, **arguments
    )
    assert replay.idempotent_replay and replay.import_id == first.import_id
    for overrides in ({"dataset_id": "different-dataset"}, {"allow_unlinked": True}):
        with pytest.raises(TextImportRejected, match="different metadata"):
            text.import_bytes(
                content,
                txt_defaults={"id": "stable", "patient_id": patient_id},
                **arguments,
                **overrides,
            )
    with pytest.raises(TextImportRejected, match="different metadata"):
        text.import_bytes(
            content, txt_defaults={"id": "different-id", "patient_id": patient_id}, **arguments
        )
    engine.dispose()


def test_long_notes_keep_exact_offsets_and_oversized_notes_fail_atomically(tmp_path: Path) -> None:
    fhir, bounded, engine = _services(tmp_path)
    _import_structured(fhir)
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        assert patient is not None
        patient_id = patient.internal_id
    content = ("HISTORY:\r\nSYNTHETIC. No fever. " + "Uncertain history. " * 8000).encode()
    arguments = dict(
        source_format=SourceFormat.TXT,
        original_filename="long.txt",
        source_locator="fixture://long.txt",
        synthetic=True,
        synthetic_seed=20261123,
        txt_defaults={"id": "long", "patient_id": patient_id},
    )
    with pytest.raises(TextImportRejected, match="per-note size"):
        bounded.import_bytes(content, **arguments)
    text = ClinicalTextService(
        engine,
        max_upload_bytes=200000,
        max_note_bytes=180000,
        max_notes=10,
        chunk_characters=1000,
        chunk_overlap=100,
    )
    report = text.import_bytes(content, **arguments)
    note = text.get_note(UUID(patient_id), report.notes[0].note_id)
    assert len(note.chunks) > 100
    assert note.original_text == content.decode()
    assert note.timestamp == note.imported_at and note.timestamp_basis == "imported_at"
    assert note.dataset_id == "local-clinical-text" and note.synthetic is True
    assert note.provenance.importer_version == "1.1.0"
    assert all(note.text[c.start_offset : c.end_offset] == c.text for c in note.chunks)
    assert all(c.original_start_offset is not None for c in note.chunks)
    engine.dispose()


def test_migration_keeps_existing_chunk_ids_and_labels_legacy_offsets(tmp_path: Path) -> None:
    fhir, _, engine = _services(tmp_path)
    _import_structured(fhir)
    with Session(engine) as session:
        before = [
            (row.internal_id, row.text) for row in session.scalars(select(ClinicalNoteChunkRecord))
        ]
    engine.dispose()
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{tmp_path / 'clinical-text.db'}")
    command.downgrade(config, "0004_clinical_text")
    command.upgrade(config, "head")
    command.check(config)
    with Session(engine) as session:
        chunks = session.scalars(select(ClinicalNoteChunkRecord)).all()
        assert [(row.internal_id, row.text) for row in chunks] == before
        assert all(row.chunker_version == "legacy-characters-1" for row in chunks)
        assert all(
            row.original_start_offset is None and row.original_end_offset is None for row in chunks
        )
    engine.dispose()


def test_legacy_txt_replay_checks_metadata_and_note_updates_preserve_patient_scope(
    tmp_path: Path,
) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        assert patient is not None
        patient_id = patient.internal_id
    second = fhir.import_bytes(
        b'{"resourceType":"Patient","id":"other-synthetic","meta":{"tag":[{"code":"SYNTHETIC"}]}}',
        original_filename="other.json",
        source_locator="fixture://other.json",
        dataset_id="mage-med-synthetic-r4",
        synthetic_seed=20261123,
    )
    other_patient_id = str(second.resources[0].normalized_id)
    arguments = dict(
        source_format=SourceFormat.TXT,
        original_filename="legacy.txt",
        source_locator="fixture://legacy.txt",
        synthetic=True,
        synthetic_seed=20261123,
    )
    original = b"SYNTHETIC source statement, not a generated fact."
    first = text.import_bytes(
        original, txt_defaults={"id": "stable-note", "patient_id": patient_id}, **arguments
    )
    with Session(engine) as session, session.begin():
        manifest = session.get(ImportManifestRecord, str(first.import_id))
        assert manifest is not None
        manifest.validation_summary = {"scope": "legacy"}
    replay = text.import_bytes(
        original, txt_defaults={"id": "stable-note", "patient_id": patient_id}, **arguments
    )
    assert replay.idempotent_replay is True
    with pytest.raises(TextImportRejected, match="different metadata"):
        text.import_bytes(
            original,
            txt_defaults={"id": "stable-note", "patient_id": other_patient_id},
            **arguments,
        )
    with pytest.raises(TextImportRejected, match="patient scope"):
        text.import_bytes(
            original + b" Changed.",
            txt_defaults={"id": "stable-note", "patient_id": other_patient_id},
            **arguments,
        )
    note_id = first.notes[0].note_id
    before = text.get_note(UUID(patient_id), note_id)
    updated = text.import_bytes(
        original + b" Changed.",
        txt_defaults={"id": "stable-note", "patient_id": patient_id},
        **arguments,
    )
    assert updated.notes[0].note_id == note_id
    after = text.get_note(UUID(patient_id), note_id)
    assert before.source_artifact_id != after.source_artifact_id
    assert {chunk.chunk_id for chunk in before.chunks}.isdisjoint(
        {chunk.chunk_id for chunk in after.chunks}
    )
    with Session(engine) as session:
        source = session.get(SourceArtifactRecord, str(before.source_artifact_id))
        assert source is not None and source.raw_content == original.decode()
    engine.dispose()


def test_repeat_text_import_is_idempotent(tmp_path: Path) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    content = _linked_payload(engine)
    first = text.import_bytes(
        content,
        source_format=SourceFormat.JSON,
        original_filename="notes.json",
        source_locator="fixture://notes.json",
        synthetic=True,
        synthetic_seed=20261123,
    )
    replay = text.import_bytes(
        content,
        source_format=SourceFormat.JSON,
        original_filename="notes.json",
        source_locator="fixture://notes.json",
        synthetic=True,
        synthetic_seed=20261123,
    )
    assert replay.import_id == first.import_id
    assert replay.idempotent_replay is True
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ClinicalNoteRecord)) == 5
    engine.dispose()


def test_wrong_patient_mapping_is_rejected_even_with_unlinked_opt_in(tmp_path: Path) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    second_patient = {
        "resourceType": "Patient",
        "id": "second-synthetic-patient",
        "meta": {"tag": [{"code": "SYNTHETIC"}]},
    }
    fhir.import_bytes(
        json.dumps(second_patient).encode(),
        original_filename="second-patient.json",
        source_locator="fixture://second-patient.json",
        dataset_id="mage-med-synthetic-r4",
        synthetic_seed=20261123,
    )
    with Session(engine) as session:
        patients = session.scalars(select(PatientRecord).order_by(PatientRecord.internal_id)).all()
        encounter = session.scalar(select(EncounterRecord))
        assert len(patients) == 2 and encounter is not None
        wrong_patient = next(item for item in patients if item.internal_id != encounter.patient_id)
    payload = {
        "id": "wrong-patient-note",
        "text": "SYNTHETIC wrong-patient mapping test; not clinician-authored.",
        "patient_id": wrong_patient.internal_id,
        "encounter_id": encounter.internal_id,
    }
    for allow_unlinked in (False, True):
        with pytest.raises(TextImportRejected, match="different patients"):
            text.import_bytes(
                json.dumps(payload).encode(),
                source_format=SourceFormat.JSON,
                original_filename="wrong.json",
                source_locator="fixture://wrong.json",
                synthetic=True,
                synthetic_seed=20261123,
                allow_unlinked=allow_unlinked,
            )
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ClinicalNoteRecord)) == 1
    engine.dispose()


def test_txt_and_csv_without_verified_mapping_remain_unlinked(tmp_path: Path) -> None:
    _, text, engine = _services(tmp_path)
    for source_format, content in (
        (SourceFormat.TXT, b"SYNTHETIC unlinked TXT note"),
        (SourceFormat.CSV, b"id,note_type,text\ncsv-1,progress,SYNTHETIC unlinked CSV note\n"),
    ):
        report = text.import_bytes(
            content,
            source_format=source_format,
            original_filename=f"note.{source_format.value}",
            source_locator=f"fixture://note.{source_format.value}",
            dataset_id=f"unlinked-{source_format.value}",
            allow_unlinked=True,
            synthetic=True,
            synthetic_seed=20261123,
        )
        assert report.notes[0].status is TextNoteImportStatus.UNLINKED
        assert report.notes[0].patient_id is None
    engine.dispose()


def test_unlinked_note_can_be_linked_only_by_verified_internal_mapping(
    tmp_path: Path,
) -> None:
    fhir, text, engine = _services(tmp_path)
    _import_structured(fhir)
    original = {
        "id": "mapping-transition-note",
        "text": "SYNTHETIC mapping transition note; not clinician-authored.",
    }
    unlinked = text.import_bytes(
        json.dumps(original).encode(),
        source_format=SourceFormat.JSON,
        allow_unlinked=True,
        original_filename="unlinked.json",
        source_locator="fixture://unlinked.json",
        synthetic=True,
        synthetic_seed=20261123,
    )
    assert unlinked.notes[0].status is TextNoteImportStatus.UNLINKED
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        assert patient is not None
        patient_id = patient.internal_id
    linked_payload = {**original, "patient_id": patient_id}
    linked = text.import_bytes(
        json.dumps(linked_payload).encode(),
        source_format=SourceFormat.JSON,
        original_filename="linked.json",
        source_locator="fixture://linked.json",
        synthetic=True,
        synthetic_seed=20261123,
    )
    assert linked.notes[0].status is TextNoteImportStatus.UPDATED
    assert str(linked.notes[0].patient_id) == patient_id
    with Session(engine) as session:
        note = session.get(ClinicalNoteRecord, str(linked.notes[0].note_id))
        assert note is not None and note.patient_id == patient_id
    engine.dispose()


def test_fhir_document_reference_reads_only_allowlisted_relative_text(tmp_path: Path) -> None:
    attachment_root = tmp_path / "attachments"
    attachment_root.mkdir()
    (attachment_root / "linked.txt").write_text(
        "SYNTHETIC linked FHIR note; not clinician-authored.", encoding="utf-8"
    )
    fhir, _, engine = _services(tmp_path, attachment_root)
    payload = json.loads(FHIR_FIXTURE.read_text(encoding="utf-8"))
    document_reference = payload["entry"][6]["resource"]
    document_reference["content"] = [
        {
            "attachment": {
                "contentType": "text/plain",
                "url": "linked.txt",
                "title": "SYNTHETIC linked note",
            }
        }
    ]
    report = fhir.import_bytes(
        json.dumps(payload).encode(),
        original_filename="linked-bundle.json",
        source_locator="fixture://linked-bundle.json",
        dataset_id="linked-fhir",
        synthetic_seed=20261123,
    )
    outcome = next(item for item in report.resources if item.resource_type == "DocumentReference")
    assert outcome.status.value == "imported"
    with Session(engine) as session:
        note = session.scalar(select(ClinicalNoteRecord))
        assert note is not None
        assert note.content_origin is NoteContentOrigin.FHIR_LOCAL_FILE
        assert note.source_label == "linked.txt"
        assert note.original_text.startswith("SYNTHETIC linked FHIR note")
        assert session.scalar(select(func.count()).select_from(ClinicalNoteChunkRecord)) >= 1
    engine.dispose()
