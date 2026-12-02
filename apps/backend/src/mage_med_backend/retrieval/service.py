"""Patient-scoped four-channel deterministic evidence retrieval, without generation."""

from time import perf_counter
from typing import Literal
from uuid import UUID

from mage_med_contracts.embeddings import EmbeddingScope, EmbeddingSearchRequest
from mage_med_contracts.retrieval import (
    RetrievalMethod,
    RetrievalMethodStatus,
    RetrievalRequest,
    RetrievalResponse,
    RetrievedEvidence,
)
from mage_med_knowledge_graph import GraphScopeError, Neo4jGraphRepository
from mage_med_retrieval.embedding import EmbeddingUnavailable, canonical_json
from mage_med_retrieval.fusion import RankedHit, fuse, lexical_scores, process_query, ranked, tokens
from mage_med_retrieval.index import IndexIncompatible, IndexUnavailable
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
from sqlalchemy import select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.embeddings.service import EmbeddingNotFound, EmbeddingService
from mage_med_backend.graph_sync import GraphSyncError, GraphSyncService
from mage_med_backend.persistence.models import EmbeddingIndexRecord
from mage_med_backend.retrieval.graph import verified_paths
from mage_med_backend.retrieval.store import (
    RetrievalInputError,
    RetrievalSourceError,
    RetrievalStore,
)


def searchable(item: RetrievedEvidence) -> str:
    if item.content is not None:
        return item.content
    # Identifiers, timestamps and provenance are filters/metadata, not keyword evidence.
    excluded = {
        "internal_id",
        "patient_id",
        "encounter_id",
        "schema_version",
        "modality",
        "source_artifact_id",
        "import_manifest_id",
        "source_locator",
        "source_resource_type",
        "source_resource_id",
        "event_time",
        "event_date",
        "recorded_time",
        "imported_at",
        "provenance",
    }
    return canonical_json(
        {key: value for key, value in (item.structured_fact or {}).items() if key not in excluded}
    ).decode()


@secured_service
class RetrievalService:
    def __init__(
        self,
        store: RetrievalStore,
        embeddings: EmbeddingService,
        graph: Neo4jGraphRepository,
        *,
        graph_timeout_seconds: float = 5.0,
    ) -> None:
        self.store = store
        self.embeddings = embeddings
        self.graph = graph
        self.graph_timeout_seconds = graph_timeout_seconds

    def retrieve(self, patient_id: UUID, request: RetrievalRequest) -> RetrievalResponse:
        started = perf_counter()
        try:
            query, terms = process_query(request.query)
        except ValueError as exc:
            raise RetrievalInputError(str(exc)) from exc
        snapshot = self.store.snapshot(patient_id, request.encounter_id)
        eligible = snapshot.eligible(request)
        scope = EmbeddingScope(kind="patient", patient_id=patient_id)
        index_id = request.index_id
        # A caller-supplied index must belong to this patient even during degradation.
        if index_id is not None:
            with Session(self.store.engine) as session:
                record = session.get(EmbeddingIndexRecord, str(index_id))
                if record is None or record.patient_id != str(patient_id):
                    raise EmbeddingNotFound("embedding index was not found in patient scope")
        channels: dict[RetrievalMethod, list[RankedHit]] = {}
        statuses: dict[RetrievalMethod, RetrievalMethodStatus] = {
            method: RetrievalMethodStatus(method=method, status="not_run")
            for method in ("structured", "keyword", "vector", "graph")
        }
        stale: list[str] = []
        missing: list[str] = []
        texts = {key: searchable(item) for key, item in eligible.items()}
        lexical_started = perf_counter()
        lexical = lexical_scores(texts, terms)
        lexical_ms = (perf_counter() - lexical_started) * 1000
        if request.mode == "hybrid":
            begin = perf_counter()
            structured = []
            for key, item in eligible.items():
                if item.structured_fact is not None and terms:
                    score = len(set(tokens(texts[key])).intersection(terms)) / len(terms)
                    if score:
                        structured.append(RankedHit(item, score))
            channels["structured"] = ranked(structured, request.limits.structured)
            statuses["structured"] = RetrievalMethodStatus(
                method="structured",
                status="available",
                candidate_count=len(channels["structured"]),
                latency_ms=(perf_counter() - begin) * 1000,
            )
            begin = perf_counter()
            channels["keyword"] = ranked(
                [RankedHit(eligible[key], score) for key, score in lexical.items()],
                request.limits.keyword,
            )
            statuses["keyword"] = RetrievalMethodStatus(
                method="keyword",
                status="available",
                candidate_count=len(channels["keyword"]),
                latency_ms=lexical_ms + (perf_counter() - begin) * 1000,
            )
        if request.mode != "graph_only":
            begin = perf_counter()
            try:
                if index_id is None:
                    with Session(self.store.engine) as session:
                        record = session.scalar(
                            select(EmbeddingIndexRecord)
                            .where(EmbeddingIndexRecord.patient_id == str(patient_id))
                            .order_by(
                                EmbeddingIndexRecord.created_at.desc(),
                                EmbeddingIndexRecord.internal_id.desc(),
                            )
                            .limit(1)
                        )
                        if record is not None:
                            index_id = UUID(record.internal_id)
                if index_id is None:
                    raise IndexUnavailable("no patient index")
                by_chunk = {
                    item.source.chunk_id: item for item in eligible.values() if item.source.chunk_id
                }
                result = self.embeddings.search(
                    scope,
                    EmbeddingSearchRequest(index_id=index_id, query=query, top_k=1),
                    eligible_source_ids=set(by_chunk),
                    candidate_limit=request.limits.vector,
                )
                channels["vector"] = [
                    RankedHit(by_chunk[match.source.source_id], match.score)
                    for match in result.matches
                ]
                statuses["vector"] = RetrievalMethodStatus(
                    method="vector",
                    status="available",
                    candidate_count=len(channels["vector"]),
                    latency_ms=(perf_counter() - begin) * 1000,
                )
            except (EmbeddingUnavailable, IndexUnavailable) as exc:
                reason = (
                    "stale_or_incompatible_index"
                    if isinstance(exc, IndexIncompatible)
                    else "model_or_index_unavailable"
                )
                (stale if isinstance(exc, IndexIncompatible) else missing).append(
                    "vector:" + reason
                )
                statuses["vector"] = RetrievalMethodStatus(
                    method="vector",
                    status="unavailable",
                    latency_ms=(perf_counter() - begin) * 1000,
                    reason=reason,
                )
        rejected = 0
        if request.mode != "vector_only":
            begin = perf_counter()
            try:
                seed_scores: dict[UUID, float] = {}
                maximum = max(lexical.values(), default=1)
                for key, score in lexical.items():
                    item = eligible[key]
                    record_id = item.source.document_id or item.source.record_id
                    seed_scores[record_id] = max(seed_scores.get(record_id, 0), score / maximum)
                for hit in channels.get("vector", []):
                    record_id = hit.evidence.source.document_id or hit.evidence.source.record_id
                    seed_scores[record_id] = max(seed_scores.get(record_id, 0), (hit.score + 1) / 2)
                selected = dict(
                    sorted(seed_scores.items(), key=lambda pair: (-pair[1], str(pair[0])))[
                        : request.limits.graph_seeds
                    ]
                )
                paths = (
                    self.graph.expand_retrieval(
                        patient_id,
                        list(selected),
                        hops=request.limits.graph_hops,
                        limit=request.limits.graph,
                        timeout_seconds=self.graph_timeout_seconds,
                    )
                    if selected
                    else []
                )
                hits, rejected = (
                    verified_paths(
                        GraphSyncService(self.store.engine, self.graph),
                        patient_id,
                        paths,
                        selected,
                        eligible,
                    )
                    if paths
                    else ([], 0)
                )
                channels["graph"] = ranked(hits, request.limits.graph)
                statuses["graph"] = RetrievalMethodStatus(
                    method="graph",
                    status="degraded" if rejected else "available",
                    candidate_count=len(channels["graph"]),
                    latency_ms=(perf_counter() - begin) * 1000,
                    reason="unverified_graph_paths_rejected" if rejected else None,
                )
                if rejected:
                    stale.append("graph:unverified_paths_rejected")
                if not selected:
                    missing.append("graph:no_matching_seed")
                elif not paths:
                    missing.append("graph:no_paths")
            except (
                Neo4jError,
                ServiceUnavailable,
                SessionExpired,
                GraphScopeError,
                GraphSyncError,
            ):
                statuses["graph"] = RetrievalMethodStatus(
                    method="graph",
                    status="unavailable",
                    reason="graph_unavailable_or_projection_missing",
                    latency_ms=(perf_counter() - begin) * 1000,
                )
                missing.append("graph:unavailable_or_projection_missing")
        if (
            self.store.snapshot(patient_id, request.encounter_id).fingerprint
            != snapshot.fingerprint
        ):
            raise RetrievalSourceError("canonical sources changed during retrieval; retry")
        results = fuse(channels, request)
        active = [item for item in statuses.values() if item.status != "not_run"]
        available = [item for item in active if item.status in {"available", "degraded"}]
        status: Literal["available", "degraded", "unavailable"] = (
            "unavailable"
            if not available
            else "available"
            if all(item.status == "available" for item in active)
            else "degraded"
        )
        if not results:
            missing.append("no_verified_evidence_matched")
        return RetrievalResponse(
            patient_id=patient_id,
            mode=request.mode,
            status=status,
            normalized_query=query,
            query_terms=terms,
            filters=request.model_dump(
                mode="json",
                include={"date_from", "date_to", "include_unknown_time", "encounter_id"},
            ),
            limits=request.limits,
            weights=request.weights,
            rrf_k=request.rrf_k,
            index_id=index_id,
            source_fingerprint=snapshot.fingerprint,
            results=results,
            methods=list(statuses.values()),
            stale=stale,
            missing=missing,
            rejected_graph_paths=rejected,
            elapsed_ms=(perf_counter() - started) * 1000,
        )
