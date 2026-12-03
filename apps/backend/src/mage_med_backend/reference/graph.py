"""Deterministic reference projection; this is not a reference GraphRAG retriever."""

import re
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from mage_med_contracts import AssertionType
from mage_med_contracts.reference import ReferencePath, ReferenceProjectionReport
from mage_med_ingestion.reference_corpus import CorpusError, canonical, checksum
from mage_med_knowledge_graph import GraphNode, GraphRelation, NodeKind, RelationKind
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from mage_med_knowledge_graph.repository import _node_parameters

from mage_med_backend.auth import secured_service
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.reference.service import (
    CorpusSnapshot,
    ReferenceCorpusService,
    corpus_key,
    data_checksum,
    document_id,
    entity_id,
)
from mage_med_backend.retrieval.service import searchable
from mage_med_backend.retrieval.store import RetrievalStore, normal


@dataclass
class ReferenceProjection:
    nodes: dict[UUID, GraphNode]
    relationships: dict[UUID, GraphRelation]
    bridges: dict[UUID, GraphRelation]
    fingerprint: str
    patient_fingerprint: str | None = None


def literal_match(text: str, terms: list[str]) -> tuple[int, int] | None:
    matches = [
        m.span()
        for term in terms
        if (m := re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE))
    ]
    return min(matches) if matches else None


@secured_service
class ReferenceGraphService:
    def __init__(
        self, corpus: ReferenceCorpusService, repository: ReferenceGraphRepository
    ) -> None:
        self.corpus = corpus
        self.engine = corpus.engine
        self.repository = repository

    def _projection(
        self, snapshot: CorpusSnapshot, patient_id: UUID | None = None
    ) -> ReferenceProjection:
        package = snapshot.package
        manifest = package.manifest
        key = corpus_key(manifest.corpus_id, manifest.corpus_version)
        fingerprint = checksum(
            canonical(
                {
                    "data": data_checksum(package),
                    "imported_at": snapshot.imported_at.isoformat(),
                    "chunk_ids": [c.internal_id for c in snapshot.chunks],
                }
            )
        )
        common = {
            "reference_scope": str(key),
            "corpus_id": manifest.corpus_id,
            "corpus_version": manifest.corpus_version,
            "projection_source": "reference_corpus",
            "projection_version": "reference-graph-1.0.0",
            "corpus_fingerprint": fingerprint,
        }
        projection = ReferenceProjection({}, {}, {}, fingerprint)
        docs = {d.document_id: d for d in manifest.documents}
        doc_ids = {d.document_id: document_id(manifest, d.document_id) for d in manifest.documents}
        source_ids = {
            d.document_id: entity_id(key, "source", d.document_id) for d in manifest.documents
        }

        def node(
            identifier: UUID,
            kind: NodeKind,
            doc_key: str,
            properties: dict[str, Any],
            *,
            extracted: bool = False,
        ) -> GraphNode:
            value = GraphNode(
                id=identifier,
                kind=kind,
                source_artifact_id=source_ids[doc_key],
                provenance_id=entity_id(key, "provenance", doc_key),
                imported_at=snapshot.imported_at,
                event_time=docs[doc_key].publication_date,
                assertion_type=AssertionType.EXTRACTED if extracted else AssertionType.OBSERVED,
                properties={**common, **properties},
            )
            projection.nodes[value.id] = value
            return value

        def edge(
            kind: RelationKind,
            source: GraphNode,
            target: GraphNode,
            doc_key: str,
            properties: dict[str, Any] | None = None,
        ) -> None:
            identity = (properties or {}).get("catalog_relationship_id", "")
            identifier = entity_id(key, kind.value, f"{source.id}:{target.id}:{identity}")
            value = GraphRelation(
                id=identifier,
                kind=kind,
                source_id=source.id,
                source_kind=source.kind,
                target_id=target.id,
                target_kind=target.kind,
                source_artifact_id=source_ids[doc_key],
                provenance_id=entity_id(key, "provenance", doc_key),
                created_at=snapshot.imported_at,
                assertion_type=AssertionType.EXTRACTED,
                properties={**common, **(properties or {})},
            )
            projection.relationships[value.id] = value

        document_nodes = {}
        source_nodes = {}
        for d in manifest.documents:
            source_nodes[d.document_id] = node(
                source_ids[d.document_id],
                NodeKind.SOURCE_ARTIFACT,
                d.document_id,
                {
                    "sha256": d.sha256,
                    "source_url": str(d.source_url),
                    "upstream_sha256": d.upstream_sha256,
                    "license": d.license,
                    "permission_url": str(d.permission_url),
                    "permission_sha256": d.permission.sha256,
                    "synthetic": d.synthetic,
                },
            )
            document_nodes[d.document_id] = node(
                doc_ids[d.document_id],
                NodeKind.EVIDENCE_DOCUMENT,
                d.document_id,
                {
                    "title": d.title,
                    "publisher": d.publisher,
                    "source_url": str(d.source_url),
                    "document_version": d.version,
                    "version_basis": d.version_basis,
                    "content_sha256": d.sha256,
                    "publication_date": d.publication_date.isoformat()
                    if d.publication_date
                    else None,
                    "source_updated_date": d.source_updated_date.isoformat()
                    if d.source_updated_date
                    else None,
                    "license": d.license,
                    "attribution": d.attribution,
                    "synthetic": d.synthetic,
                },
            )
            edge(
                RelationKind.DERIVED_FROM,
                document_nodes[d.document_id],
                source_nodes[d.document_id],
                d.document_id,
            )

        concepts = {}
        for c in package.concepts:
            concepts[c.concept_id] = node(
                entity_id(key, "concept", c.concept_id),
                NodeKind.CLINICAL_CONCEPT,
                c.source.document_id,
                {
                    "label": c.label,
                    "category": c.category,
                    "aliases": c.aliases,
                    "system": str(c.system) if c.system else None,
                    "code": c.code,
                    "version": c.terminology_version,
                    "curation": c.curation,
                    "curator": c.curator,
                    "source_document_id": str(doc_ids[c.source.document_id]),
                    "source_start_offset": c.source.start_offset,
                    "source_end_offset": c.source.end_offset,
                    "source_quote": c.source.quote,
                },
                extracted=True,
            )
            edge(
                RelationKind.DERIVED_FROM,
                concepts[c.concept_id],
                source_nodes[c.source.document_id],
                c.source.document_id,
            )

        source_by_document = {str(v): k for k, v in doc_ids.items()}
        for chunk in snapshot.chunks:
            doc_key = source_by_document[chunk.document_id]
            chunk_node = node(
                UUID(chunk.internal_id),
                NodeKind.EVIDENCE_CHUNK,
                doc_key,
                {
                    "document_id": chunk.document_id,
                    "text": chunk.text,
                    "sha256": chunk.sha256,
                    "start_offset": chunk.start_offset,
                    "end_offset": chunk.end_offset,
                    "original_start_offset": chunk.original_start_offset,
                    "original_end_offset": chunk.original_end_offset,
                    "section": chunk.section,
                    "chunker_version": chunk.chunker_version,
                },
            )
            edge(RelationKind.DERIVED_FROM, chunk_node, document_nodes[doc_key], doc_key)
            edge(RelationKind.DERIVED_FROM, chunk_node, source_nodes[doc_key], doc_key)
            original_span = package.texts[doc_key][
                chunk.original_start_offset : chunk.original_end_offset
            ]
            for c in package.concepts:
                match = literal_match(original_span, [c.label, *c.aliases])
                if match:
                    low, high = (chunk.original_start_offset + v for v in match)
                    edge(
                        RelationKind.MENTIONS_CONCEPT,
                        chunk_node,
                        concepts[c.concept_id],
                        doc_key,
                        {
                            "source_start_offset": low,
                            "source_end_offset": high,
                            "source_quote": package.texts[doc_key][low:high],
                            "mapping_basis": "literal-source-mention-1.0.0",
                            "curation": "candidate",
                        },
                    )
        for r in package.relationships:
            source = concepts[r.source_id]
            target = concepts[r.target_id]
            edge(
                RelationKind(r.kind),
                source,
                target,
                r.source.document_id,
                {
                    "source_start_offset": r.source.start_offset,
                    "source_end_offset": r.source.end_offset,
                    "source_quote": r.source.quote,
                    "catalog_relationship_id": r.relationship_id,
                    "curation": r.curation,
                    "curator": r.curator,
                },
            )

        if patient_id is not None:
            patient = RetrievalStore(self.engine).snapshot(patient_id)
            projection.patient_fingerprint = patient.fingerprint
            canonical_graph, _, _ = GraphSyncService(self.engine, self.repository).build_projection(
                patient_id=patient_id
            )
            # Source text is only read locally. No patient text becomes corpus content.
            for item in sorted(patient.evidence.values(), key=lambda e: str(e.evidence_id)):
                identifier = item.source.document_id or item.source.record_id
                fact = canonical_graph.nodes.get(identifier)
                if fact is None or fact.kind not in {
                    NodeKind.OBSERVATION,
                    NodeKind.CONDITION,
                    NodeKind.MEDICATION,
                    NodeKind.CLINICAL_NOTE,
                }:
                    continue
                text = item.content if item.content is not None else searchable(item)
                for c in package.concepts:
                    match = literal_match(text, [c.label, *c.aliases])
                    if match is None:
                        continue
                    target = concepts[c.concept_id]
                    identifier = entity_id(
                        key, "patient-mention", f"{patient_id}:{fact.id}:{target.id}"
                    )
                    if identifier in projection.bridges:
                        continue
                    low, high = match
                    projection.bridges[identifier] = GraphRelation(
                        id=identifier,
                        kind=RelationKind.MENTIONS_CONCEPT,
                        source_id=fact.id,
                        source_kind=fact.kind,
                        target_id=target.id,
                        target_kind=target.kind,
                        patient_id=patient_id,
                        source_artifact_id=fact.source_artifact_id,
                        provenance_id=fact.provenance_id,
                        created_at=snapshot.imported_at,
                        assertion_type=AssertionType.EXTRACTED,
                        properties={
                            **common,
                            "mapping_basis": "literal-patient-mention-1.0.0",
                            "curation": "candidate",
                            "patient_source_fingerprint": patient.fingerprint,
                            "patient_start_offset": low + (item.source.start_offset or 0)
                            if item.content is not None
                            else low,
                            "patient_end_offset": high + (item.source.start_offset or 0)
                            if item.content is not None
                            else high,
                            "offset_basis": "normalized_note"
                            if item.content is not None
                            else "canonical_structured_json",
                            "reference_source_artifact_id": str(target.source_artifact_id),
                        },
                    )
        return projection

    def synchronize_reference(
        self, corpus_id: str, version: str, *, patient_id: UUID | None = None
    ) -> ReferenceProjectionReport:
        snapshot = self.corpus.load(corpus_id, version)
        projection = self._projection(snapshot, patient_id)
        self.repository.initialize_schema()
        self.repository.replace_reference_projection(
            corpus_key(corpus_id, version),
            list(projection.nodes.values()),
            list(projection.relationships.values()),
            patient_id=patient_id,
            bridges=list(projection.bridges.values()),
        )
        if (
            self._projection(self.corpus.load(corpus_id, version), patient_id).fingerprint
            != projection.fingerprint
        ):
            raise CorpusError("reference_sources_changed_during_projection")
        if (
            patient_id is not None
            and RetrievalStore(self.engine).snapshot(patient_id).fingerprint
            != projection.patient_fingerprint
        ):
            raise CorpusError("patient_sources_changed_during_reference_projection")
        return ReferenceProjectionReport(
            corpus_id=corpus_id,
            corpus_version=version,
            fingerprint=projection.fingerprint,
            nodes=len(projection.nodes),
            relationships=len(projection.relationships),
            patient_bridges=len(projection.bridges),
        )

    def cross_tier_paths(
        self, patient_id: UUID, corpus_id: str, version: str, *, limit: int = 25
    ) -> list[ReferencePath]:
        snapshot = self.corpus.load(corpus_id, version)
        projection = self._projection(snapshot, patient_id)
        patient_graph, _, _ = GraphSyncService(self.engine, self.repository).build_projection(
            patient_id=patient_id
        )
        expected_nodes = {**patient_graph.nodes, **projection.nodes}
        expected_edges = {
            **patient_graph.relationships,
            **projection.relationships,
            **projection.bridges,
        }
        rows = self.repository.reference_paths(
            patient_id, corpus_key(corpus_id, version), limit=limit
        )
        docs = {
            str(document_id(snapshot.package.manifest, d.document_id)): d
            for d in snapshot.package.manifest.documents
        }
        results = []
        for row in rows:
            try:
                for actual in row["nodes"]:
                    expected = _node_parameters(expected_nodes[UUID(actual["id"])])
                    properties = {**expected.pop("properties"), **expected}
                    if any(normal(actual.get(k)) != normal(v) for k, v in properties.items()):
                        raise CorpusError("stale_or_foreign_reference_graph_node")
                for actual in row["relationships"]:
                    expected_edge = expected_edges[UUID(actual["properties"]["id"])]
                    properties = {
                        **expected_edge.properties,
                        "id": expected_edge.id,
                        "schema_version": expected_edge.schema_version,
                        "patient_id": expected_edge.patient_id,
                        "source_artifact_id": expected_edge.source_artifact_id,
                        "provenance_id": expected_edge.provenance_id,
                        "assertion_type": expected_edge.assertion_type,
                        "verification_status": expected_edge.verification_status,
                        "causal": False,
                    }
                    if (
                        actual["source"] != str(expected_edge.source_id)
                        or actual["target"] != str(expected_edge.target_id)
                        or actual["type"] != expected_edge.kind.value
                        or any(
                            normal(actual["properties"].get(k)) != normal(v)
                            for k, v in properties.items()
                        )
                    ):
                        raise CorpusError("stale_or_foreign_reference_graph_relationship")
                concept, chunk, document, source = row["nodes"][-4:]
                doc = docs[document["id"]]
                results.append(
                    ReferencePath(
                        patient_id=patient_id,
                        assertion_id=UUID(row["nodes"][-5]["id"]),
                        concept_id=UUID(concept["id"]),
                        concept_label=concept["label"],
                        concept_category=concept["category"],
                        document_id=UUID(document["id"]),
                        chunk_id=UUID(chunk["id"]),
                        source_artifact_id=UUID(source["id"]),
                        corpus_id=corpus_id,
                        corpus_version=version,
                        source_url=doc.source_url,
                        title=doc.title,
                        publication_date=doc.publication_date,
                        source_updated_date=doc.source_updated_date,
                        license=doc.license,
                        text=chunk["text"],
                        original_start_offset=chunk["original_start_offset"],
                        original_end_offset=chunk["original_end_offset"],
                        relationship_ids=[
                            UUID(r["properties"]["id"]) for r in row["relationships"]
                        ],
                    )
                )
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise CorpusError("stale_or_invalid_reference_graph_path") from exc
        if (
            self._projection(self.corpus.load(corpus_id, version)).fingerprint
            != projection.fingerprint
            or RetrievalStore(self.engine).snapshot(patient_id).fingerprint
            != projection.patient_fingerprint
        ):
            raise CorpusError("sources_changed_during_reference_traversal")
        return results
