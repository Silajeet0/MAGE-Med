"""Canonical, separately scoped reference GraphRAG; returns evidence, never answers."""

from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from mage_med_contracts.embeddings import EmbeddingScope, EmbeddingSearchRequest
from mage_med_contracts.reference_evidence import (
    CorpusScope,
    ReferenceChannelStatus,
    ReferenceContribution,
    ReferenceEvidence,
    ReferenceGraphEdge,
    ReferenceGraphPath,
    ReferenceMethod,
    ReferenceRetrievalRequest,
    ReferenceRetrievalResponse,
)
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_knowledge_graph import GraphScopeError
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from mage_med_knowledge_graph.repository import _node_parameters
from mage_med_retrieval.embedding import EmbeddingUnavailable
from mage_med_retrieval.fusion import lexical_scores, process_query, rank_contribution
from mage_med_retrieval.index import IndexIncompatible, IndexUnavailable
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
from sqlalchemy import select
from sqlalchemy.orm import Session

from mage_med_backend.auth import secured_service
from mage_med_backend.embeddings.service import EmbeddingNotFound
from mage_med_backend.persistence.models import EmbeddingIndexRecord
from mage_med_backend.reference.graph import ReferenceGraphService, literal_match
from mage_med_backend.reference.service import (
    CorpusSnapshot,
    ReferenceCorpusService,
    corpus_key,
    data_checksum,
    document_id,
    entity_id,
)
from mage_med_backend.retrieval.store import normal


class ReferenceAccessDenied(ValueError):
    pass


@secured_service
class ReferenceRetrievalService:
    def __init__(
        self,
        corpus: ReferenceCorpusService,
        graph: ReferenceGraphRepository | None,
        *,
        allowed_corpora: frozenset[str],
    ) -> None:
        self.corpus, self.graph = corpus, graph
        self.engine = corpus.engine
        self.allowed_corpora = allowed_corpora

    def authorize(self, scope: CorpusScope) -> None:
        if scope.authorization_key not in self.allowed_corpora:
            raise ReferenceAccessDenied("reference_corpus_access_denied")

    def _canonical(self, snapshot: CorpusSnapshot, now: datetime) -> dict[UUID, ReferenceEvidence]:
        p = snapshot.package
        m = p.manifest
        key = corpus_key(m.corpus_id, m.corpus_version)
        docs = {str(document_id(m, d.document_id)): d for d in m.documents}
        result = {}
        for chunk in snapshot.chunks:
            doc = docs[chunk.document_id]
            original = p.texts[doc.document_id]
            low, high = chunk.original_start_offset, chunk.original_end_offset
            concepts = [
                entity_id(key, "concept", c.concept_id)
                for c in p.concepts
                if literal_match(original[low:high], [c.label, *c.aliases])
            ]
            result[UUID(chunk.internal_id)] = ReferenceEvidence(
                corpus_id=m.corpus_id,
                corpus_version=m.corpus_version,
                evidence_id="ref:" + chunk.internal_id,
                document_id=UUID(chunk.document_id),
                document_version=doc.version,
                chunk_id=UUID(chunk.internal_id),
                source_artifact_id=entity_id(key, "source", doc.document_id),
                title=doc.title,
                source_organization=doc.publisher,
                source_url=str(doc.source_url),
                license=doc.license,
                publication_date=doc.publication_date,
                source_updated_date=doc.source_updated_date,
                excerpt=chunk.text,
                start_offset=chunk.start_offset,
                end_offset=chunk.end_offset,
                original_start_offset=low,
                original_end_offset=high,
                section=chunk.section,
                source_content_sha256=doc.sha256,
                chunk_sha256=chunk.sha256,
                corpus_fingerprint=data_checksum(p),
                imported_at=snapshot.imported_at,
                retrieved_at=now,
                concept_ids=concepts,
                provenance={
                    "synthetic": doc.synthetic,
                    "manifest_sha256": p.fingerprint,
                    "chunker_version": chunk.chunker_version,
                    "source_document_id": doc.document_id,
                    "attribution": doc.attribution,
                    "extraction": doc.extraction,
                    "permission_url": str(doc.permission_url),
                    "upstream_sha256": doc.upstream_sha256,
                    "source_retrieved_at": m.retrieved_at.isoformat(),
                },
                applicability_limitations=[
                    *m.limitations,
                    "Reference information does not establish a finding in this patient.",
                    "Concept mentions and associations are clinically unverified; "
                    "applicability requires review.",
                    "Publication dates may be unknown; update dates are not encounter dates.",
                ],
            )
        return result

    def _paths(
        self, snapshot: CorpusSnapshot, seeds: list[UUID], limit: int
    ) -> dict[UUID, list[ReferenceGraphPath]]:
        if self.graph is None:
            raise CorpusError("reference_graph_unavailable")
        m = snapshot.package.manifest
        projection = ReferenceGraphService(self.corpus, self.graph)._projection(snapshot)
        scope = corpus_key(m.corpus_id, m.corpus_version)
        if self.graph.corpus_counts(scope) != (
            len(projection.nodes),
            len(projection.relationships),
        ):
            raise CorpusError("reference_graph_missing_or_stale")
        rows = self.graph.corpus_paths(scope, seeds, limit=limit)
        found: dict[UUID, list[ReferenceGraphPath]] = {}
        for row in rows:
            try:
                nodes = row["nodes"]
                for actual in nodes:
                    expected = _node_parameters(projection.nodes[UUID(actual["id"])])
                    properties = {**expected.pop("properties"), **expected}
                    if any(normal(actual.get(k)) != normal(v) for k, v in properties.items()):
                        raise CorpusError("reference_graph_node_stale")
                edges = []
                for actual in row["relationships"]:
                    edge = projection.relationships[UUID(actual["properties"]["id"])]
                    properties = {
                        **edge.properties,
                        "id": edge.id,
                        "patient_id": None,
                        "source_artifact_id": edge.source_artifact_id,
                        "provenance_id": edge.provenance_id,
                        "causal": False,
                        "assertion_type": edge.assertion_type,
                        "verification_status": edge.verification_status,
                    }
                    if (actual["source"], actual["target"], actual["type"]) != (
                        str(edge.source_id),
                        str(edge.target_id),
                        edge.kind.value,
                    ) or any(
                        normal(actual["properties"].get(k)) != normal(v)
                        for k, v in properties.items()
                    ):
                        raise CorpusError("reference_graph_edge_stale")
                    edges.append(
                        ReferenceGraphEdge(
                            relationship_id=edge.id,
                            source_id=edge.source_id,
                            target_id=edge.target_id,
                            relationship_type=actual["type"],
                            provenance=normal(properties),
                        )
                    )
                path = ReferenceGraphPath(
                    node_ids=[UUID(n["id"]) for n in nodes],
                    node_kinds=[n["kind"] for n in nodes],
                    edges=edges,
                )
                found.setdefault(UUID(nodes[-3]["id"]), []).append(path)
            except (KeyError, ValueError, TypeError) as exc:
                raise CorpusError("reference_graph_path_invalid") from exc
        return found

    def resolve(self, scope: CorpusScope, evidence_id: str) -> ReferenceEvidence:
        self.authorize(scope)
        source = self._canonical(
            self.corpus.load(scope.corpus_id, scope.corpus_version), datetime.now(UTC)
        )
        if not evidence_id.startswith("ref:"):
            raise CorpusError("reference_citation_type_invalid")
        try:
            return source[UUID(evidence_id[4:])]
        except (KeyError, ValueError) as exc:
            raise CorpusError("reference_citation_missing") from exc

    def retrieve(self, request: ReferenceRetrievalRequest) -> ReferenceRetrievalResponse:
        self.authorize(request)
        begin, now = perf_counter(), datetime.now(UTC)
        query, terms = process_query(request.query)
        if not terms:
            raise ValueError("reference_query_has_no_search_terms")
        active: list[ReferenceMethod] = (
            ["vector"]
            if request.mode == "vector_only"
            else ["graph"]
            if request.mode == "graph_only"
            else ["vector", "keyword", "concept", "graph"]
        )
        all_methods: tuple[ReferenceMethod, ...] = ("vector", "keyword", "concept", "graph")
        statuses = {
            method: ReferenceChannelStatus(method=method, status="not_run")
            for method in all_methods
        }
        missing: list[str] = []
        try:
            snapshot = self.corpus.load(request.corpus_id, request.corpus_version)
        except CorpusError as exc:
            return ReferenceRetrievalResponse(
                corpus_id=request.corpus_id,
                corpus_version=request.corpus_version,
                request=request,
                status="unavailable",
                normalized_query=query,
                matched_concept_ids=[],
                source_fingerprint=None,
                results=[],
                channels=[
                    ReferenceChannelStatus(
                        method=k,
                        status="unavailable" if k in active else "not_run",
                        reason=str(exc) if k in active else None,
                    )
                    for k in statuses
                ],
                missing=[str(exc)],
                limitations=["No validated reference source available."],
                retrieved_at=now,
                elapsed_ms=(perf_counter() - begin) * 1000,
            )
        m, key = snapshot.package.manifest, corpus_key(request.corpus_id, request.corpus_version)
        known = {entity_id(key, "concept", c.concept_id): c for c in snapshot.package.concepts}
        if not set(request.concept_ids) <= known.keys():
            raise ValueError("reference_concept_outside_corpus")
        seeds = list(
            dict.fromkeys(
                request.concept_ids
                + [
                    ident
                    for ident, c in known.items()
                    if literal_match(query, [c.label, *c.aliases])
                ]
            )
        )[:16]
        canonical = self._canonical(snapshot, now)
        channels: dict[ReferenceMethod, dict[UUID, float]] = {}
        paths: dict[UUID, list[ReferenceGraphPath]] = {}
        index_id = request.index_id
        for method in active:
            try:
                if method == "keyword":
                    values = lexical_scores({k: v.excerpt for k, v in canonical.items()}, terms)
                elif method == "concept":
                    values = {
                        k: float(len(set(v.concept_ids).intersection(seeds)))
                        for k, v in canonical.items()
                        if set(v.concept_ids).intersection(seeds)
                    }
                elif method == "graph":
                    paths = self._paths(snapshot, seeds, request.graph_limit)
                    values = {k: max(1.0 / len(p.edges) for p in ps) for k, ps in paths.items()}
                    if not seeds:
                        missing.append("no_matching_reference_concepts")
                else:
                    scope = EmbeddingScope(
                        kind="reference",
                        corpus_id=request.corpus_id,
                        corpus_version=request.corpus_version,
                    )
                    if index_id is None:
                        with Session(self.engine) as session:
                            row = session.scalar(
                                select(EmbeddingIndexRecord)
                                .where(
                                    EmbeddingIndexRecord.scope_key
                                    == self.corpus.embeddings._scope_key(scope)
                                )
                                .order_by(
                                    EmbeddingIndexRecord.created_at.desc(),
                                    EmbeddingIndexRecord.internal_id.desc(),
                                )
                                .limit(1)
                            )
                            if row:
                                index_id = UUID(row.internal_id)
                    if index_id is None:
                        raise IndexUnavailable("reference_index_missing")
                    found = self.corpus.embeddings.search(
                        scope,
                        EmbeddingSearchRequest(
                            index_id=index_id, query=query, top_k=min(request.channel_limit, 50)
                        ),
                        candidate_limit=request.channel_limit,
                    )
                    values = {hit.source.source_id: hit.score for hit in found.matches}
                    if not values.keys() <= canonical.keys():
                        raise CorpusError("reference_index_source_mismatch")
                ordered = sorted(values, key=lambda k: (-values[k], str(k)))[
                    : request.channel_limit
                ]
                channels[method] = {k: values[k] for k in ordered}
                statuses[method] = ReferenceChannelStatus(
                    method=method, status="available", candidate_count=len(ordered)
                )
            except (
                CorpusError,
                GraphScopeError,
                EmbeddingUnavailable,
                EmbeddingNotFound,
                IndexUnavailable,
                IndexIncompatible,
                Neo4jError,
                ServiceUnavailable,
                SessionExpired,
            ) as exc:
                reason = (
                    str(exc)
                    if isinstance(exc, CorpusError)
                    else "reference_" + method + "_unavailable_or_stale"
                )
                statuses[method] = ReferenceChannelStatus(
                    method=method, status="unavailable", reason=reason
                )
                missing.append(reason)
        # Reject a concurrently changed canonical catalog instead of returning stale excerpts.
        if data_checksum(
            self.corpus.load(request.corpus_id, request.corpus_version).package
        ) != data_checksum(snapshot.package):
            raise CorpusError("reference_sources_changed_during_retrieval")
        parts: dict[UUID, list[ReferenceContribution]] = {}
        maximum = sum(getattr(request, k + "_weight") / (request.rrf_k + 1) for k in active)
        for method, values in channels.items():
            upper = max(values.values(), default=0)
            for rank, (ident, raw) in enumerate(values.items(), 1):
                normalized, contribution = rank_contribution(
                    raw, upper, method, getattr(request, method + "_weight"), rank, request.rrf_k
                )
                parts.setdefault(ident, []).append(
                    ReferenceContribution(
                        method=method,
                        rank=rank,
                        raw_score=raw,
                        normalized_score=normalized,
                        fusion_contribution=contribution,
                    )
                )
        results = [
            canonical[k].model_copy(
                update={
                    "contributions": v,
                    "ranking_score": min(1, sum(p.fusion_contribution for p in v) / maximum),
                    "graph_paths": paths.get(k, []),
                }
            )
            for k, v in parts.items()
        ]
        results.sort(key=lambda x: (-x.ranking_score, x.evidence_id))
        available = sum(statuses[k].status == "available" for k in active)
        return ReferenceRetrievalResponse(
            corpus_id=m.corpus_id,
            corpus_version=m.corpus_version,
            request=request,
            status="available"
            if available == len(active)
            else "degraded"
            if available
            else "unavailable",
            normalized_query=query,
            matched_concept_ids=seeds,
            source_fingerprint=data_checksum(snapshot.package),
            index_id=index_id,
            results=results[: request.top_k],
            channels=list(statuses.values()),
            missing=missing,
            limitations=m.limitations,
            retrieved_at=now,
            elapsed_ms=(perf_counter() - begin) * 1000,
        )
