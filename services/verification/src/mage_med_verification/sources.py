"""Trusted-source resolver interface and explicit in-memory fixture catalog."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import UUID

from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import EvidenceReference

SourceStatus = Literal[
    "available",
    "not_found",
    "wrong_patient",
    "identity_mismatch",
    "version_mismatch",
    "unavailable",
]


def canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def content_digest(content: str | None, fact: dict[str, Any] | None) -> str:
    if content is not None:
        return hashlib.sha256(content.encode()).hexdigest()
    # Match the existing SQLite retrieval hash contract, including ASCII escaping.
    data = json.dumps(
        fact, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class SourceResolution:
    status: SourceStatus
    evidence: RetrievedEvidence | None = None


class EvidenceResolver(Protocol):
    def resolve(self, patient_id: UUID, reference: EvidenceReference) -> SourceResolution: ...


def check_reference(
    patient_id: UUID, reference: EvidenceReference, evidence: RetrievedEvidence
) -> SourceResolution:
    if evidence.patient_id != patient_id or reference.patient_id not in {None, patient_id}:
        return SourceResolution("wrong_patient")
    if reference.evidence_id != evidence.evidence_id:
        return SourceResolution("identity_mismatch")
    if (
        reference.record_id != evidence.source.record_id
        or reference.record_type != evidence.source.record_type
    ):
        return SourceResolution("identity_mismatch")
    if (evidence.content is None) == (evidence.structured_fact is None):
        return SourceResolution("unavailable")
    try:
        actual_hash = content_digest(evidence.content, evidence.structured_fact)
    except (ValueError, TypeError, UnicodeError):
        return SourceResolution("unavailable")
    if actual_hash != evidence.source.content_sha256:
        return SourceResolution("unavailable")
    if (
        reference.source_artifact_id not in {None, evidence.source.source_artifact_id}
        or reference.content_sha256 not in {None, evidence.source.content_sha256}
        or reference.artifact_sha256 not in {None, evidence.source.artifact_sha256}
    ):
        return SourceResolution("version_mismatch")
    return SourceResolution("available", evidence)


class CatalogResolver:
    """Uses an explicitly trusted catalog, never caller-provided evidence content."""

    def __init__(self, evidence: list[RetrievedEvidence]) -> None:
        self._records = {
            (item.source.record_type, item.source.record_id): item for item in evidence
        }
        if len(self._records) != len(evidence) or len(
            {item.evidence_id for item in evidence}
        ) != len(evidence):
            raise ValueError("trusted source catalog identities must be unique")

    def resolve(self, patient_id: UUID, reference: EvidenceReference) -> SourceResolution:
        evidence = self._records.get((reference.record_type, reference.record_id))
        if evidence is None:
            return SourceResolution("not_found")
        return check_reference(patient_id, reference, evidence)
