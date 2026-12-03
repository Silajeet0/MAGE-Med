"""Atomic corpus imports reuse the established document/chunk/embedding writer."""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid5

from mage_med_contracts.embeddings import ReferenceDocumentInput, ReferenceDocumentsRequest
from mage_med_contracts.reference import (
    BiomedicalConcept,
    BiomedicalRelationship,
    CorpusImportReport,
    CorpusManifest,
)
from mage_med_ingestion import chunk_clinical_text, clean_clinical_text
from mage_med_ingestion.reference_corpus import (
    CorpusError,
    ReferencePackage,
    canonical,
    checksum,
    load_package,
    verify_span,
)
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.embeddings.service import REFERENCE_NAMESPACE, EmbeddingService
from mage_med_backend.persistence.models import (
    ReferenceChunkRecord,
    ReferenceConceptRecord,
    ReferenceCorpusRecord,
    ReferenceDocumentRecord,
    ReferenceRelationshipRecord,
)

CORPUS_NAMESPACE = UUID("0ede347b-14db-4f26-b42c-f5e5c0357136")


def corpus_key(corpus_id: str, version: str) -> UUID:
    return uuid5(CORPUS_NAMESPACE, canonical([corpus_id, version]).decode())


def entity_id(key: UUID, kind: str, source_id: str) -> UUID:
    return uuid5(key, canonical([kind, source_id]).decode())


def document_id(manifest: CorpusManifest, source_id: str) -> UUID:
    return uuid5(
        REFERENCE_NAMESPACE,
        canonical([manifest.corpus_id, manifest.corpus_version, source_id]).decode(),
    )


def data_checksum(package: ReferencePackage) -> str:
    return checksum(
        canonical(
            {
                "manifest": package.manifest.model_dump(mode="json"),
                "concepts": sorted(
                    [c.model_dump(mode="json") for c in package.concepts],
                    key=lambda c: c["concept_id"],
                ),
                "relationships": sorted(
                    [r.model_dump(mode="json") for r in package.relationships],
                    key=lambda r: r["relationship_id"],
                ),
            }
        )
    )


@dataclass(frozen=True)
class CorpusSnapshot:
    package: ReferencePackage
    imported_at: datetime
    chunks: tuple[ReferenceChunkRecord, ...]


@secured_service
class ReferenceCorpusService:
    def __init__(self, engine: Engine, embeddings: EmbeddingService) -> None:
        self.engine = engine
        self.embeddings = embeddings

    def import_package(self, path: Path) -> CorpusImportReport:
        package = load_package(path)  # All files and relationships validate before any write.
        manifest = package.manifest
        key = corpus_key(manifest.corpus_id, manifest.corpus_version)
        documents = ReferenceDocumentsRequest(
            corpus_id=manifest.corpus_id,
            corpus_version=manifest.corpus_version,
            documents=[
                ReferenceDocumentInput(
                    source_id=d.document_id,
                    title=d.title,
                    publisher=d.publisher,
                    source_locator=str(d.source_url),
                    version=d.version,
                    publication_date=d.publication_date,
                    license=d.license,
                    text=package.texts[d.document_id],
                    synthetic=d.synthetic,
                )
                for d in manifest.documents
            ],
        )
        with Session(self.engine) as session, session.begin():
            previous = session.get(ReferenceCorpusRecord, str(key))
            if previous is not None and (
                previous.manifest_sha256 != package.fingerprint
                or previous.data_sha256 != data_checksum(package)
            ):
                raise CorpusError("corpus_version_conflict")
            result = self.embeddings._import_documents(documents, session)
            if previous is None:
                session.add(
                    ReferenceCorpusRecord(
                        internal_id=str(key),
                        corpus_id=manifest.corpus_id,
                        corpus_version=manifest.corpus_version,
                        manifest_json=manifest.model_dump(mode="json"),
                        manifest_sha256=package.fingerprint,
                        data_sha256=data_checksum(package),
                        imported_at=datetime.now(UTC),
                    )
                )
                session.flush()
                for concept in package.concepts:
                    session.add(
                        ReferenceConceptRecord(
                            internal_id=str(entity_id(key, "concept", concept.concept_id)),
                            corpus_key=str(key),
                            source_id=concept.concept_id,
                            document_id=str(document_id(manifest, concept.source.document_id)),
                            record_json=concept.model_dump(mode="json"),
                        )
                    )
                session.flush()
                for relation in package.relationships:
                    session.add(
                        ReferenceRelationshipRecord(
                            internal_id=str(
                                entity_id(key, "relationship", relation.relationship_id)
                            ),
                            corpus_key=str(key),
                            source_id=relation.relationship_id,
                            source_concept_id=str(entity_id(key, "concept", relation.source_id)),
                            target_concept_id=str(entity_id(key, "concept", relation.target_id)),
                            document_id=str(document_id(manifest, relation.source.document_id)),
                            record_json=relation.model_dump(mode="json"),
                        )
                    )
            report = CorpusImportReport(
                corpus_id=manifest.corpus_id,
                corpus_version=manifest.corpus_version,
                manifest_sha256=package.fingerprint,
                documents=len(result.document_ids),
                chunks=result.chunk_count,
                concepts=len(package.concepts),
                relationships=len(package.relationships),
                reused=previous is not None,
            )
        self.load(manifest.corpus_id, manifest.corpus_version)
        return report

    def load(self, corpus_id: str, version: str) -> CorpusSnapshot:
        """Verify persisted content/metadata in one SQLite snapshot; no source fetch."""
        with self.engine.connect() as connection:
            connection.exec_driver_sql("BEGIN")
            with Session(bind=connection) as session:
                row = session.get(ReferenceCorpusRecord, str(corpus_key(corpus_id, version)))
                if row is None:
                    raise CorpusError("reference_corpus_not_found")
                manifest = CorpusManifest.model_validate(row.manifest_json)
                if checksum(canonical(row.manifest_json)) != row.manifest_sha256:
                    raise CorpusError("stale_reference_manifest")
                texts: dict[str, str] = {}
                chunks: list[ReferenceChunkRecord] = []
                for doc in manifest.documents:
                    stored = session.get(
                        ReferenceDocumentRecord, str(document_id(manifest, doc.document_id))
                    )
                    if (
                        stored is None
                        or checksum(stored.original_text.encode()) != doc.sha256
                        or stored.content_sha256 != doc.sha256
                    ):
                        raise CorpusError("stale_reference_document")
                    expected = ReferenceDocumentInput(
                        source_id=doc.document_id,
                        title=doc.title,
                        publisher=doc.publisher,
                        source_locator=str(doc.source_url),
                        version=doc.version,
                        publication_date=doc.publication_date,
                        license=doc.license,
                        text=stored.original_text,
                        synthetic=doc.synthetic,
                    )
                    if (
                        checksum(canonical(expected.model_dump(mode="json")))
                        != stored.request_sha256
                        or expected.model_dump(mode="json", exclude={"text"})
                        != stored.metadata_json
                    ):
                        raise CorpusError("stale_reference_metadata")
                    texts[doc.document_id] = stored.original_text
                    if clean_clinical_text(stored.original_text) != stored.text:
                        raise CorpusError("stale_reference_normalization")
                    pieces = session.scalars(
                        select(ReferenceChunkRecord)
                        .where(ReferenceChunkRecord.document_id == stored.internal_id)
                        .order_by(ReferenceChunkRecord.chunk_index)
                    ).all()
                    expected_chunks = chunk_clinical_text(
                        UUID(stored.internal_id),
                        stored.text,
                        max_characters=1000,
                        overlap_characters=100,
                        extract_sections=True,
                        original_text=stored.original_text,
                    )
                    if len(pieces) != len(expected_chunks):
                        raise CorpusError("missing_or_extra_reference_chunks")
                    for chunk, expected_chunk in zip(pieces, expected_chunks, strict=True):
                        if any(
                            getattr(chunk, name) != getattr(expected_chunk, name)
                            for name in (
                                "text",
                                "start_offset",
                                "end_offset",
                                "original_start_offset",
                                "original_end_offset",
                                "sha256",
                                "chunk_index",
                                "section",
                                "chunker_version",
                            )
                        ) or chunk.internal_id != str(expected_chunk.internal_id):
                            raise CorpusError("stale_reference_chunk")
                    chunks.extend(pieces)
                concepts = tuple(
                    BiomedicalConcept.model_validate(c.record_json)
                    for c in session.scalars(
                        select(ReferenceConceptRecord)
                        .where(ReferenceConceptRecord.corpus_key == row.internal_id)
                        .order_by(ReferenceConceptRecord.source_id)
                    )
                )
                relationships = tuple(
                    BiomedicalRelationship.model_validate(r.record_json)
                    for r in session.scalars(
                        select(ReferenceRelationshipRecord)
                        .where(ReferenceRelationshipRecord.corpus_key == row.internal_id)
                        .order_by(ReferenceRelationshipRecord.source_id)
                    )
                )
                # Import order is part of the immutable catalog, independent of SQL row order.
                canonical_data = {
                    "manifest": row.manifest_json,
                    "concepts": sorted(
                        [c.model_dump(mode="json") for c in concepts], key=lambda c: c["concept_id"]
                    ),
                    "relationships": sorted(
                        [r.model_dump(mode="json") for r in relationships],
                        key=lambda r: r["relationship_id"],
                    ),
                }
                if checksum(canonical(canonical_data)) != row.data_sha256:
                    raise CorpusError("stale_reference_catalog")
                for source in [c.source for c in concepts] + [r.source for r in relationships]:
                    verify_span(source, texts)
                package = ReferencePackage(
                    manifest, texts, concepts, relationships, row.manifest_sha256
                )
                imported_at = (
                    row.imported_at.replace(tzinfo=UTC)
                    if row.imported_at.tzinfo is None
                    else row.imported_at
                )
                return CorpusSnapshot(package, imported_at, tuple(chunks))
