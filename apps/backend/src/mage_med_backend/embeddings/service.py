"""SQLite-owned source selection and metadata, with rebuildable isolated FAISS artifacts."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4, uuid5

import numpy as np
from mage_med_contracts.embeddings import (
    EmbeddingIndexManifest,
    EmbeddingIndexReport,
    EmbeddingMatch,
    EmbeddingScope,
    EmbeddingSearchRequest,
    EmbeddingSearchResponse,
    EmbeddingSource,
    ReferenceDocumentsRequest,
    ReferenceDocumentsResponse,
)
from mage_med_ingestion import chunk_clinical_text, clean_clinical_text
from mage_med_retrieval.embedding import (
    EmbeddingInputError,
    EmbeddingProvider,
    canonical_json,
    runtime_versions,
    sha256,
)
from mage_med_retrieval.index import FaissArtifacts, IndexIncompatible, IndexUnavailable
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.persistence.models import (
    ClinicalNoteChunkRecord,
    ClinicalNoteRecord,
    EmbeddingIndexRecord,
    PatientRecord,
    ReferenceChunkRecord,
    ReferenceDocumentRecord,
)

REFERENCE_NAMESPACE = UUID("0b3f2a91-f085-412a-8e7b-774c99f060b2")


class EmbeddingNotFound(LookupError):
    """A source/index does not exist within the requested patient or corpus scope."""


@dataclass(frozen=True)
class SourceText:
    source: EmbeddingSource
    text: str


@secured_service
class EmbeddingService:
    def __init__(
        self,
        engine: Engine,
        provider: EmbeddingProvider,
        index_root: Path,
        *,
        max_sources: int = 2048,
    ) -> None:
        self._engine = engine
        self.provider = provider
        self.artifacts = FaissArtifacts(index_root, cpu_threads=provider.cpu_threads)
        self._max_sources = max_sources
        self._lock = threading.RLock()

    def import_documents(self, request: ReferenceDocumentsRequest) -> ReferenceDocumentsResponse:
        if len({document.source_id for document in request.documents}) != len(request.documents):
            raise EmbeddingInputError("duplicate reference document IDs")
        ids: list[UUID] = []
        chunks_count = 0
        reused = True
        with Session(self._engine) as session, session.begin():
            for document in request.documents:
                if "\x00" in document.text:
                    raise EmbeddingInputError("reference documents cannot contain NUL bytes")
                cleaned = clean_clinical_text(document.text)
                document_id = uuid5(
                    REFERENCE_NAMESPACE,
                    canonical_json(
                        [request.corpus_id, request.corpus_version, document.source_id]
                    ).decode("utf-8"),
                )
                ids.append(document_id)
                digest = sha256(canonical_json(document.model_dump(mode="json")))
                existing = session.get(ReferenceDocumentRecord, str(document_id))
                if existing is not None:
                    if existing.request_sha256 != digest:
                        raise IndexIncompatible(
                            "reference document version conflict; provide a new corpus version"
                        )
                    chunks_count += len(
                        session.scalars(
                            select(ReferenceChunkRecord).where(
                                ReferenceChunkRecord.document_id == str(document_id)
                            )
                        ).all()
                    )
                    continue
                reused = False
                session.add(
                    ReferenceDocumentRecord(
                        internal_id=str(document_id),
                        corpus_id=request.corpus_id,
                        corpus_version=request.corpus_version,
                        source_id=document.source_id,
                        kind=document.kind,
                        metadata_json=document.model_dump(mode="json", exclude={"text"}),
                        content_sha256=sha256(document.text.encode("utf-8")),
                        request_sha256=digest,
                        original_text=document.text,
                        text=cleaned,
                        imported_at=datetime.now(UTC),
                    )
                )
                session.flush()
                chunks = chunk_clinical_text(
                    document_id,
                    cleaned,
                    max_characters=1000,
                    overlap_characters=100,
                    extract_sections=True,
                    original_text=document.text,
                )
                if document.embedding_granularity == "document":
                    whole = chunk_clinical_text(
                        document_id,
                        cleaned,
                        max_characters=len(cleaned),
                        overlap_characters=0,
                        extract_sections=False,
                        original_text=document.text,
                    )
                    chunks = tuple(
                        chunk.model_copy(
                            update={
                                "internal_id": uuid5(
                                    REFERENCE_NAMESPACE,
                                    f"whole-document:{document_id}:{chunk.sha256}",
                                ),
                                "chunker_version": "whole-document-1.0.0",
                            }
                        )
                        for chunk in whole
                    )
                for chunk in chunks:
                    if chunk.original_start_offset is None or chunk.original_end_offset is None:
                        raise EmbeddingInputError(
                            "reference chunk has no original source alignment"
                        )
                    session.add(
                        ReferenceChunkRecord(
                            internal_id=str(chunk.internal_id),
                            document_id=str(document_id),
                            chunk_index=chunk.chunk_index,
                            text=chunk.text,
                            sha256=chunk.sha256,
                            start_offset=chunk.start_offset,
                            end_offset=chunk.end_offset,
                            original_start_offset=chunk.original_start_offset,
                            original_end_offset=chunk.original_end_offset,
                            section=chunk.section,
                            chunker_version=chunk.chunker_version,
                        )
                    )
                chunks_count += len(chunks)
        return ReferenceDocumentsResponse(
            corpus_id=request.corpus_id,
            corpus_version=request.corpus_version,
            document_ids=ids,
            chunk_count=chunks_count,
            reused=reused,
        )

    def _items(self, session: Session, scope: EmbeddingScope) -> list[SourceText]:
        items: list[SourceText] = []
        if scope.kind == "patient":
            if session.get(PatientRecord, str(scope.patient_id)) is None:
                raise EmbeddingNotFound("patient scope was not found")
            rows = session.execute(
                select(ClinicalNoteChunkRecord, ClinicalNoteRecord)
                .join(
                    ClinicalNoteRecord,
                    ClinicalNoteChunkRecord.note_id == ClinicalNoteRecord.internal_id,
                )
                .where(ClinicalNoteRecord.patient_id == str(scope.patient_id))
                .order_by(ClinicalNoteChunkRecord.internal_id)
                .limit(self._max_sources + 1)
            ).all()
            for chunk, note in rows:
                if note.text[chunk.start_offset : chunk.end_offset] != chunk.text:
                    raise IndexUnavailable("note chunk offsets do not match source text")
                items.append(
                    SourceText(
                        EmbeddingSource(
                            source_id=UUID(chunk.internal_id),
                            document_id=UUID(note.internal_id),
                            source_kind="clinical_note_chunk",
                            sha256=chunk.sha256,
                            source_artifact_id=UUID(note.source_artifact_id),
                            document_sha256=sha256(note.original_text.encode("utf-8")),
                            source_locator=note.source_locator,
                            chunker_version=chunk.chunker_version,
                            start_offset=chunk.start_offset,
                            end_offset=chunk.end_offset,
                            original_start_offset=chunk.original_start_offset,
                            original_end_offset=chunk.original_end_offset,
                            section=chunk.section,
                            synthetic=bool(note.provenance["synthetic"]),
                        ),
                        chunk.text,
                    )
                )
        else:
            reference_rows = session.execute(
                select(ReferenceChunkRecord, ReferenceDocumentRecord)
                .join(
                    ReferenceDocumentRecord,
                    ReferenceChunkRecord.document_id == ReferenceDocumentRecord.internal_id,
                )
                .where(
                    ReferenceDocumentRecord.corpus_id == scope.corpus_id,
                    ReferenceDocumentRecord.corpus_version == scope.corpus_version,
                )
                .order_by(ReferenceChunkRecord.internal_id)
                .limit(self._max_sources + 1)
            ).all()
            for reference_chunk, document in reference_rows:
                metadata = document.metadata_json
                if (
                    sha256(document.original_text.encode("utf-8")) != document.content_sha256
                    or document.text[reference_chunk.start_offset : reference_chunk.end_offset]
                    != reference_chunk.text
                ):
                    raise IndexUnavailable("reference source text or offsets are inconsistent")
                if document.kind not in {"document", "evidence_document"}:
                    raise IndexUnavailable("invalid reference source kind")
                items.append(
                    SourceText(
                        EmbeddingSource.model_validate(
                            {
                                "source_id": reference_chunk.internal_id,
                                "document_id": document.internal_id,
                                "source_kind": document.kind,
                                "document_sha256": document.content_sha256,
                                "sha256": reference_chunk.sha256,
                                "source_locator": metadata["source_locator"],
                                "chunker_version": reference_chunk.chunker_version,
                                "start_offset": reference_chunk.start_offset,
                                "end_offset": reference_chunk.end_offset,
                                "original_start_offset": reference_chunk.original_start_offset,
                                "original_end_offset": reference_chunk.original_end_offset,
                                "section": reference_chunk.section,
                                "synthetic": metadata["synthetic"],
                                "title": metadata["title"],
                                "publisher": metadata["publisher"],
                                "document_version": metadata["version"],
                                "publication_date": metadata["publication_date"],
                                "license": metadata["license"],
                            }
                        ),
                        reference_chunk.text,
                    )
                )
        if len(items) > self._max_sources:
            raise EmbeddingInputError("source count exceeds the configured embedding limit")
        for item in items:
            if sha256(item.text.encode("utf-8")) != item.source.sha256:
                raise IndexUnavailable("source text does not match its stored checksum")
        return items

    @staticmethod
    def _fingerprint(items: list[SourceText]) -> str:
        return sha256(canonical_json([item.source.model_dump(mode="json") for item in items]))

    @staticmethod
    def _scope_key(scope: EmbeddingScope) -> str:
        return sha256(canonical_json(scope.model_dump(mode="json")))

    def _existing(
        self, session: Session, build_key: str, scope: EmbeddingScope, fingerprint: str
    ) -> EmbeddingIndexReport | None:
        record = session.scalar(
            select(EmbeddingIndexRecord).where(EmbeddingIndexRecord.build_key == build_key)
        )
        if record is None:
            return None
        if sha256(canonical_json(record.manifest_json)) != record.manifest_sha256:
            raise IndexUnavailable("SQLite embedding metadata checksum is inconsistent")
        manifest, _ = self.artifacts.load(
            scope,
            UUID(record.internal_id),
            manifest_sha256=record.manifest_sha256,
            model=self.provider.spec,
            source_fingerprint=fingerprint,
        )
        if manifest.model_dump(mode="json") != record.manifest_json:
            raise IndexUnavailable("SQLite and persisted embedding metadata disagree")
        return EmbeddingIndexReport(manifest=manifest, reused=True)

    def build(self, scope: EmbeddingScope, *, rebuild: bool = False) -> EmbeddingIndexReport:
        with self._lock:
            with Session(self._engine) as session:
                items = self._items(session, scope)
                if not items:
                    raise EmbeddingInputError("no source chunks exist in the requested scope")
                fingerprint = self._fingerprint(items)
                build_key = sha256(
                    canonical_json(
                        {
                            "scope": scope.model_dump(mode="json"),
                            "sources": fingerprint,
                            "model": self.provider.spec.model_dump(mode="json"),
                            "libraries": runtime_versions(),
                            "batch_size": self.provider.batch_size,
                            "cpu_threads": self.provider.cpu_threads,
                        }
                    )
                )
                if not rebuild:
                    existing = self._existing(session, build_key, scope, fingerprint)
                    if existing:
                        return existing
            batches = []
            window_counts: list[int] = []
            inference_ms = 0.0
            model_load_ms = 0.0
            for offset in range(0, len(items), self.provider.batch_size):
                selected = items[offset : offset + self.provider.batch_size]
                batch = self.provider.encode([item.text for item in selected])
                if batch.vectors.shape != (len(selected), self.provider.spec.dimensions):
                    raise IndexUnavailable("embedding provider returned an inconsistent matrix")
                batches.append(batch.vectors)
                window_counts.extend(batch.window_counts)
                inference_ms += batch.inference_ms
                model_load_ms += batch.model_load_ms
            vectors = np.ascontiguousarray(np.concatenate(batches), dtype=np.float32)
            data = self.artifacts.serialize(vectors)
            manifest = EmbeddingIndexManifest(
                index_id=uuid4(),
                scope=scope,
                model=self.provider.spec,
                source_fingerprint=fingerprint,
                created_at=datetime.now(UTC),
                faiss_sha256=sha256(data),
                vector_count=len(items),
                sources=[item.source for item in items],
                window_counts=window_counts,
                library_versions=runtime_versions(),
                batch_size=self.provider.batch_size,
                cpu_threads=self.provider.cpu_threads,
                inference_ms=inference_ms,
                model_load_ms=model_load_ms,
            )
            # Serialize publication across workers and verify sources again after inference.
            with self._engine.begin() as connection:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
                with Session(bind=connection) as session:
                    if self._fingerprint(self._items(session, scope)) != fingerprint:
                        raise IndexIncompatible(
                            "sources changed during embedding; retry with a fresh snapshot"
                        )
                    if not rebuild:
                        existing = self._existing(session, build_key, scope, fingerprint)
                        if existing:
                            return existing
                    else:
                        # Preserve prior immutable artifacts and metadata for traceability.
                        # Move only the derived reuse key so future builds find this generation.
                        prior = session.scalar(
                            select(EmbeddingIndexRecord).where(
                                EmbeddingIndexRecord.build_key == build_key
                            )
                        )
                        if prior is not None:
                            prior.build_key = sha256(
                                f"superseded:{build_key}:{prior.internal_id}".encode()
                            )
                            session.flush()
                    manifest_sha = self.artifacts.publish(manifest, data)
                    session.add(
                        EmbeddingIndexRecord(
                            internal_id=str(manifest.index_id),
                            build_key=build_key,
                            scope_key=self._scope_key(scope),
                            patient_id=str(scope.patient_id) if scope.patient_id else None,
                            manifest_json=manifest.model_dump(mode="json"),
                            manifest_sha256=manifest_sha,
                            created_at=manifest.created_at,
                        )
                    )
                    session.flush()
            return EmbeddingIndexReport(manifest=manifest)

    def _load_index(
        self, scope: EmbeddingScope, index_id: UUID
    ) -> tuple[EmbeddingIndexManifest, object, list[SourceText]]:
        with Session(self._engine) as session:
            record = session.get(EmbeddingIndexRecord, str(index_id))
            if record is None or record.scope_key != self._scope_key(scope):
                raise EmbeddingNotFound("embedding index was not found in the requested scope")
            if sha256(canonical_json(record.manifest_json)) != record.manifest_sha256:
                raise IndexUnavailable("SQLite embedding metadata checksum is inconsistent")
            items = self._items(session, scope)
            manifest, index = self.artifacts.load(
                scope,
                index_id,
                manifest_sha256=record.manifest_sha256,
                model=self.provider.spec,
                source_fingerprint=self._fingerprint(items),
            )
            if manifest.model_dump(mode="json") != record.manifest_json:
                raise IndexUnavailable("SQLite and persisted embedding metadata disagree")
            return manifest, index, items

    def get_index(self, scope: EmbeddingScope, index_id: UUID) -> EmbeddingIndexManifest:
        return self._load_index(scope, index_id)[0]

    def search(
        self,
        scope: EmbeddingScope,
        request: EmbeddingSearchRequest,
        *,
        eligible_source_ids: set[UUID] | None = None,
        candidate_limit: int | None = None,
    ) -> EmbeddingSearchResponse:
        if candidate_limit is not None and not 1 <= candidate_limit <= 500:
            raise EmbeddingInputError("candidate limit must be between 1 and 500")
        manifest, index, _ = self._load_index(scope, request.index_id)
        query = self.provider.encode([request.query])
        with Session(self._engine) as session:
            items = self._items(session, scope)
        if self._fingerprint(items) != manifest.source_fingerprint:
            raise IndexIncompatible("sources changed during query inference; rebuild the index")
        positions = self.artifacts.search(
            index, query.vectors, manifest.sources, manifest.vector_count
        )
        # Apply eligibility before top-k so older high-scoring rows cannot hide in-window text.
        if eligible_source_ids is not None:
            positions = [
                item
                for item in positions
                if manifest.sources[item[0]].source_id in eligible_source_ids
            ]
        positions = positions[: candidate_limit or request.top_k]
        text_by_id = {item.source.source_id: item.text for item in items}
        return EmbeddingSearchResponse(
            index_id=manifest.index_id,
            model=manifest.model,
            inference_ms=query.inference_ms,
            matches=[
                EmbeddingMatch(
                    rank=rank,
                    score=score,
                    source=manifest.sources[position],
                    text=text_by_id[manifest.sources[position].source_id],
                )
                for rank, (position, score) in enumerate(positions, start=1)
            ],
        )
