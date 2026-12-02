import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from embedding_helpers import make_engine
from generation_helpers import UnitLLM
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.importing import ClinicalTextService, FhirImportService
from mage_med_backend.main import create_app
from mage_med_backend.retrieval.store import RetrievalSourceError, RetrievalStore
from mage_med_backend.verification.service import VerificationService
from mage_med_contracts import SourceFormat
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationClaim,
    VerificationOptions,
    VerificationRequest,
)
from retrieval_helpers import UnitGraph
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from conftest import AvailableConnectivity

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def verified_store(tmp_path):
    engine, scope = make_engine(tmp_path)
    payload = (
        (ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json")
        .read_bytes()
        .replace(b"3a00db93-1f84-5801-b358-bf9b46340c8d", b"2d9b6a95-973e-4e52-83c1-6b5143a0bc3d")
    )
    imported = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        payload,
        original_filename="synthetic.json",
        source_locator="fixture://verification-other.json",
        dataset_id="verification-other-patient",
        synthetic_seed=20261124,
    )
    other_id = next(
        item.normalized_id for item in imported.resources if item.resource_type == "Patient"
    )
    assert isinstance(other_id, UUID) and other_id != scope.patient_id
    ClinicalTextService(
        engine,
        max_upload_bytes=1024 * 1024,
        max_note_bytes=262144,
        max_notes=100,
        chunk_characters=1000,
        chunk_overlap=100,
    ).import_bytes(
        json.dumps(
            {
                "notes": [
                    {
                        "id": "other-private",
                        "patient_id": str(other_id),
                        "note_type": "progress",
                        "authored_at": "2026-01-15T09:25:00Z",
                        "text": "SYNTHETIC OTHER-PATIENT PRIVATE TEST CONTENT",
                    }
                ]
            }
        ).encode(),
        source_format=SourceFormat.JSON,
        original_filename="synthetic-notes.json",
        source_locator="fixture://verification-other-notes.json",
        dataset_id="verification-other-notes",
        synthetic=True,
        synthetic_seed=20261124,
    )
    store = RetrievalStore(engine)
    own = store.snapshot(scope.patient_id)
    note = next(
        item
        for item in own.evidence.values()
        if item.content is not None and item.timestamp is not None
    )
    foreign = next(
        item
        for item in store.snapshot(other_id).evidence.values()
        if item.content and "OTHER-PATIENT PRIVATE" in item.content
    )
    yield engine, scope.patient_id, other_id, store, note, foreign
    engine.dispose()


def packet(item):
    return VerificationRequest(
        options=VerificationOptions(as_of=datetime(2026, 2, 1, tzinfo=UTC)),
        evidence=[EvidenceReference.from_evidence(item)],
        claims=[
            VerificationClaim(
                claim_id="c1", kind="source_quote", text=item.content, citations=[item.evidence_id]
            )
        ],
    )


def test_canonical_sqlite_source_and_invalid_reference_reports(verified_store):
    _, patient_id, _, store, note, _ = verified_store
    service = VerificationService(store)
    valid = service.verify(patient_id, packet(note))
    assert valid.reference_integrity == "passed" and valid.outcome == "requires_human_review"
    request = packet(note)
    missing = request.model_copy(
        update={"evidence": [request.evidence[0].model_copy(update={"record_id": UUID(int=99)})]}
    )
    report = service.verify(patient_id, missing)
    assert report.outcome == "rejected"
    assert "source_not_found" in {item.code for item in report.issues}


def test_foreign_owner_is_checked_without_loading_foreign_text(verified_store):
    engine, patient_id, other_id, store, _, foreign = verified_store
    statements = []

    def capture(connection, cursor, statement, parameters, context, executemany):
        statements.append((statement, parameters))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        request = packet(foreign)
        reference = request.evidence[0].model_copy(update={"patient_id": patient_id})
        report = VerificationService(store).verify(
            patient_id, request.model_copy(update={"evidence": [reference]})
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert report.outcome == "rejected" and report.sources[0].status == "wrong_patient"
    assert "OTHER-PATIENT PRIVATE" not in report.model_dump_json()
    assert str(other_id) not in report.model_dump_json()
    lookups = [
        sql for sql, parameters in statements if str(foreign.source.record_id) in str(parameters)
    ]
    assert lookups and all(
        "clinical_notes.text" not in sql and "clinical_note_chunks.text" not in sql
        for sql in lookups
    )


def test_changed_snapshot_rejects_the_report_for_retry(verified_store):
    from mage_med_backend.persistence.models import ObservationRecord

    engine, patient_id, _, store, note, _ = verified_store
    original, calls = store.snapshot, 0

    def changing(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            with Session(engine) as session, session.begin():
                value = session.scalar(
                    select(ObservationRecord).where(ObservationRecord.patient_id == str(patient_id))
                )
                value.value_text = "SYNTHETIC changed while verifying"
        return original(*args, **kwargs)

    store.snapshot = changing
    with pytest.raises(RetrievalSourceError, match="changed"):
        VerificationService(store).verify(patient_id, packet(note))


@pytest.mark.anyio
async def test_verification_api_scope_validation_and_payload_free_logs(verified_store, capsys):
    engine, patient_id, other_id, _, note, foreign = verified_store
    app = create_app(
        Settings(database_url=str(engine.url)),
        neo4j_connectivity=AvailableConnectivity(),
        retrieval_graph=UnitGraph(engine),
        llm_provider=UnitLLM(),
    )
    path = f"/api/v1/patients/{patient_id}/verification"
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        result = await client.post(path, json=packet(note).model_dump(mode="json"))
        assert (
            result.status_code == 200
            and result.json()["factual_entailment"] == "requires_human_review"
        )
        denied = await client.post(
            path,
            json=packet(note).model_dump(mode="json"),
            headers={"X-Patient-Scope": str(other_id)},
        )
        assert denied.status_code == 403
        wrong = await client.post(path, json=packet(foreign).model_dump(mode="json"))
        assert wrong.status_code == 200 and wrong.json()["outcome"] == "rejected"
        assert wrong.json()["sources"][0]["source_href"] is None
        assert "OTHER-PATIENT PRIVATE" not in wrong.text and str(other_id) not in wrong.text
        invalid = packet(note).model_dump(mode="json")
        invalid["options"]["as_of"] = "2026-02-01T00:00:00"
        assert (await client.post(path, json=invalid)).status_code == 422
        missing = await client.post(
            f"/api/v1/patients/{UUID(int=99)}/verification",
            json=packet(note).model_dump(mode="json"),
        )
        assert missing.status_code == 404
    logs = capsys.readouterr().err
    assert "/patients/{patient_id}/verification" in logs
    assert "SYNTHETIC" not in logs and str(patient_id) not in logs and str(other_id) not in logs
