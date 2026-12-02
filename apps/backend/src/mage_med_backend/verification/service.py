"""Resolve source identity without trusting caller-supplied clinical content."""

from uuid import UUID

from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationReport,
    VerificationRequest,
)
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import SourceResolution, check_reference
from sqlalchemy import select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.persistence.models import ClinicalNoteChunkRecord, ClinicalNoteRecord
from mage_med_backend.retrieval.store import (
    MODELS,
    PatientSnapshot,
    RetrievalSourceError,
    RetrievalStore,
)


class SqliteEvidenceResolver:
    def __init__(self, store: RetrievalStore, snapshot: PatientSnapshot) -> None:
        self.store = store
        self.snapshot = snapshot
        self.by_record = {
            (item.source.record_type, item.source.record_id): item
            for item in snapshot.evidence.values()
        }

    def resolve(self, patient_id: UUID, reference: EvidenceReference) -> SourceResolution:
        if self.snapshot.patient_id != patient_id:
            return SourceResolution("wrong_patient")
        evidence = self.by_record.get((reference.record_type, reference.record_id))
        if evidence is not None:
            return check_reference(patient_id, reference, evidence)
        # Read only ownership for unknown hints, never foreign clinical text/values.
        with Session(self.store.engine) as session:
            if reference.record_type == "clinical_note_chunk":
                query = (
                    select(ClinicalNoteRecord.patient_id)
                    .join(ClinicalNoteChunkRecord)
                    .where(ClinicalNoteChunkRecord.internal_id == str(reference.record_id))
                )
            else:
                model = next(model for model, kind in MODELS if kind == reference.record_type)
                query = select(model.patient_id).where(
                    model.internal_id == str(reference.record_id)
                )
            row = session.execute(query).one_or_none()
        if row is None:
            return SourceResolution("not_found")
        return SourceResolution("wrong_patient" if row[0] != str(patient_id) else "unavailable")


@secured_service
class VerificationService:
    def __init__(self, store: RetrievalStore, verifier: EvidenceVerifier | None = None) -> None:
        self.store = store
        self.verifier = verifier or EvidenceVerifier()

    def from_snapshot(
        self,
        patient_id: UUID,
        request: VerificationRequest,
        snapshot: PatientSnapshot,
        *,
        server_retrieval: bool = False,
    ) -> VerificationReport:
        if snapshot.patient_id != patient_id:
            raise RetrievalSourceError("verification snapshot is outside patient scope")
        if request.options.coverage == "complete_supplied_dataset" and {
            ref.evidence_id for ref in request.evidence
        } != set(snapshot.evidence):
            request = request.model_copy(
                update={"options": request.options.model_copy(update={"coverage": "partial"})}
            )
        return self.verifier.verify(
            patient_id,
            request,
            SqliteEvidenceResolver(self.store, snapshot),
            context_origin="server_retrieval_selection"
            if server_retrieval
            else "caller_declared_selection",
        )

    def verify(self, patient_id: UUID, request: VerificationRequest) -> VerificationReport:
        snapshot = self.store.snapshot(patient_id)
        report = self.from_snapshot(patient_id, request, snapshot)
        if self.store.snapshot(patient_id).fingerprint != snapshot.fingerprint:
            raise RetrievalSourceError("sources changed during verification; retry")
        return report
