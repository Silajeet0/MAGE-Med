"""Patient-authorized inspection of real graph records, enriched from checked sources."""

from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from mage_med_contracts.graph_explorer import (
    ExplorerEdge,
    ExplorerNode,
    ExplorerPath,
    GraphExploreRequest,
    GraphExploreResponse,
)
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_knowledge_graph import GraphNode, GraphScopeError, NodeKind
from mage_med_knowledge_graph.repository import _node_parameters
from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired

from mage_med_backend.auth import require_patient
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.harness.service import HarnessService
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.retrieval import ReferenceAccessDenied, ReferenceRetrievalService
from mage_med_backend.retrieval.store import normal


def _view_order(
    nodes: dict[UUID, GraphNode],
    paths: list[ExplorerPath],
    center: UUID | None,
) -> list[UUID]:
    # Keep validated saved reference paths visible when patient facts exceed the
    # view budget. This changes presentation only, after authorization/filtering.
    reference_nodes = {
        key
        for path in paths
        if path.basis == "reference_retrieval" and set(path.node_ids) <= nodes.keys()
        for key in path.node_ids
    }
    return sorted(
        nodes,
        key=lambda key: (
            key != center,
            nodes[key].kind != NodeKind.PATIENT,
            key not in reference_nodes,
            nodes[key].patient_id is None,
            str(key),
        ),
    )


class GraphExplorerService:
    def __init__(self, harness: HarnessService, reference: ReferenceRetrievalService) -> None:
        self.harness, self.reference = harness, reference
        self.engine = harness.engine
        self.graph = reference.graph

    def explore(self, patient_id: UUID, request: GraphExploreRequest) -> GraphExploreResponse:
        require_patient(patient_id, self.engine)
        snapshot = self.harness.sources.snapshot(patient_id)
        nodes: dict[UUID, Any] = {}
        edges: dict[UUID, Any] = {}
        paths: list[ExplorerPath] = []
        notices = [
            "Source correspondence is not medical entailment. ASSOCIATED_WITH is noncausal.",
            "No populated application projection for tier 4; no hypothesis nodes invented.",
        ]
        if self.graph is None:
            raise HTTPException(503, "graph_service_unavailable")
        patient_projection, _, _ = GraphSyncService(self.engine, self.graph).build_projection(
            patient_id=patient_id
        )
        try:
            actual = self.graph.explorer_patient_properties(patient_id)
        except GraphScopeError:
            return GraphExploreResponse(
                patient_id=patient_id,
                synthetic=all(e.synthetic for e in snapshot.evidence.values()),
                status="empty",
                nodes=[],
                edges=[],
                paths=[],
                request=request,
                truncated=False,
                limitations=[
                    "Patient graph projection is absent; "
                    "canonical records were not projected automatically."
                ],
            )
        candidate_cap_reached = len(actual["nodes"]) >= 200 or len(actual["edges"]) >= 600
        if candidate_cap_reached:
            notices.append(
                "Patient candidate view reached its 200-node/600-edge cap; it may be incomplete."
            )
        for row in actual["nodes"]:
            node = patient_projection.nodes.get(UUID(row["id"]))
            if node is None:
                continue  # No unsupported inference/source node is invented or exposed.
            expected = _node_parameters(node)
            expected = {**expected.pop("properties"), **expected}
            if node.kind == NodeKind.CLINICAL_CONCEPT:
                # Shared concepts can have another owner's display/source metadata.
                expected = {
                    k: v
                    for k, v in expected.items()
                    if k
                    in {"id", "kind", "tier", "patient_id", "code_system", "code", "code_version"}
                }
            if any(normal(row.get(k)) != normal(v) for k, v in expected.items()):
                raise HTTPException(409, "patient_graph_stale")
            nodes[node.id] = node
        for row in actual["edges"]:
            edge = patient_projection.relationships.get(UUID(row["properties"]["id"]))
            if edge is None or edge.source_id not in nodes or edge.target_id not in nodes:
                continue
            expected = {
                "id": edge.id,
                "patient_id": edge.patient_id,
                "source_artifact_id": edge.source_artifact_id,
                "provenance_id": edge.provenance_id,
                "assertion_type": edge.assertion_type,
                "verification_status": edge.verification_status,
                "causal": False,
                **edge.properties,
            }
            if (
                row["source"] != str(edge.source_id)
                or row["target"] != str(edge.target_id)
                or row["type"] != edge.kind.value
                or any(normal(row["properties"].get(k)) != normal(v) for k, v in expected.items())
            ):
                raise HTTPException(409, "patient_graph_edge_stale")
            edges[edge.id] = edge
        reference_projection = None
        reference_details: dict[UUID, dict[str, Any]] = {}
        if request.include_reference:
            from mage_med_contracts.reference_evidence import CorpusScope

            self.reference.authorize(
                CorpusScope(corpus_id=request.corpus_id, corpus_version=request.corpus_version)
            )
            try:
                corpus = self.reference.corpus.load(request.corpus_id, request.corpus_version)
                service = ReferenceGraphService(self.reference.corpus, self.graph)
                real = service.cross_tier_paths(
                    patient_id, request.corpus_id, request.corpus_version, limit=100
                )
                reference_projection = service._projection(corpus, patient_id)
                from mage_med_backend.reference.service import corpus_key, entity_id

                manifest = corpus.package.manifest
                documents = {
                    entity_id(
                        corpus_key(manifest.corpus_id, manifest.corpus_version),
                        "source",
                        d.document_id,
                    ): d
                    for d in manifest.documents
                }
                for reference_node in reference_projection.nodes.values():
                    document = documents[reference_node.source_artifact_id]
                    details: dict[str, Any] = {
                        "title": document.title,
                        "document_version": document.version,
                        "source_url": str(document.source_url),
                        "corpus_id": manifest.corpus_id,
                        "corpus_version": manifest.corpus_version,
                        "license": document.license,
                    }
                    if reference_node.kind == NodeKind.EVIDENCE_CHUNK:
                        props = reference_node.properties
                        details["original_excerpt"] = corpus.package.texts[document.document_id][
                            props["original_start_offset"] : props["original_end_offset"]
                        ]
                        details["original_start_offset"] = props["original_start_offset"]
                        details["original_end_offset"] = props["original_end_offset"]
                    reference_details[reference_node.id] = details

                expected_edges = {
                    **patient_projection.relationships,
                    **reference_projection.relationships,
                    **reference_projection.bridges,
                }
                expected_nodes = {**patient_projection.nodes, **reference_projection.nodes}
                for i, path in enumerate(real):
                    ordered = [patient_id]
                    for edge_id in path.relationship_ids:
                        edge = expected_edges[edge_id]
                        if ordered[-1] not in {edge.source_id, edge.target_id}:
                            raise CorpusError("disconnected_reference_path")
                        ordered.append(
                            edge.target_id if ordered[-1] == edge.source_id else edge.source_id
                        )
                    for key in ordered:
                        nodes[key] = expected_nodes[key]
                    for key in path.relationship_ids:
                        edges[key] = expected_edges[key]
                    paths.append(
                        ExplorerPath(
                            id=f"cross:{i}",
                            evidence_id="ref:" + str(path.chunk_id),
                            basis="patient_reference_traversal",
                            node_ids=ordered,
                            edge_ids=path.relationship_ids,
                        )
                    )
            except CorpusError:
                notices.append(
                    "Reference corpus or projection unavailable/stale; reference nodes omitted."
                )
        if request.workflow_id:
            view = self.harness.store.view(patient_id, request.workflow_id)
            if view.state.context.source_snapshot_sha256 != snapshot.fingerprint:
                notices.append("Saved patient evidence is stale; retrieval highlights omitted.")
            elif view.review_packet:
                packet = view.review_packet
                for item in packet.evidence:
                    for relation in item.graph_relationships:
                        if relation.relationship_id in edges:
                            edge = edges[relation.relationship_id]
                            paths.append(
                                ExplorerPath(
                                    id=f"patient:{item.evidence_id}:{edge.id}",
                                    evidence_id=str(item.evidence_id),
                                    basis="patient_retrieval_relationship",
                                    node_ids=[edge.source_id, edge.target_id],
                                    edge_ids=[edge.id],
                                )
                            )
                if reference_projection and view.state.context.reference_request:
                    scope = view.state.context.reference_request
                    if (scope.corpus_id, scope.corpus_version) == (
                        request.corpus_id,
                        request.corpus_version,
                    ):
                        try:
                            fresh = self.reference._paths(
                                self.reference.corpus.load(scope.corpus_id, scope.corpus_version),
                                scope.concept_ids,
                                100,
                            )
                            for reference_item in (
                                packet.evidence_package.external_reference_evidence
                                if packet.evidence_package
                                else []
                            ):
                                for index, retrieval_path in enumerate(reference_item.graph_paths):
                                    if retrieval_path not in fresh.get(reference_item.chunk_id, []):
                                        continue
                                    for key in retrieval_path.node_ids:
                                        nodes[key] = reference_projection.nodes[key]
                                    for retrieval_edge in retrieval_path.edges:
                                        edges[retrieval_edge.relationship_id] = (
                                            reference_projection.relationships[
                                                retrieval_edge.relationship_id
                                            ]
                                        )
                                    paths.append(
                                        ExplorerPath(
                                            id=f"retrieval:{reference_item.evidence_id}:{index}",
                                            evidence_id=reference_item.evidence_id,
                                            basis="reference_retrieval",
                                            node_ids=retrieval_path.node_ids,
                                            edge_ids=[
                                                e.relationship_id for e in retrieval_path.edges
                                            ],
                                        )
                                    )
                        except CorpusError:
                            notices.append(
                                "Saved reference retrieval paths are unavailable; "
                                "no highlight invented."
                            )
        # Encounter/time apply to patient facts. Reference document dates are not patient times.
        eligible = {patient_id}
        for key, node in nodes.items():
            if node.patient_id is None:
                continue
            source = next(
                (
                    v
                    for v in snapshot.evidence.values()
                    if v.source.record_id == key or v.source.document_id == key
                ),
                None,
            )
            encounter = source.encounter_id if source else None
            if (
                request.encounter_id
                and key != request.encounter_id
                and encounter != request.encounter_id
            ):
                continue
            if node.kind not in {NodeKind.PATIENT, NodeKind.ENCOUNTER} and (
                request.date_from or request.date_to
            ):
                when = (
                    date.fromisoformat(str(normal(node.event_time))[:10])
                    if node.event_time
                    else None
                )
                if (
                    when is None
                    or (request.date_from and when < request.date_from)
                    or (request.date_to and when > request.date_to)
                ):
                    continue
            eligible.add(key)
        if request.encounter_id or request.date_from or request.date_to:
            kept_paths = [
                p
                for p in paths
                if p.basis != "patient_reference_traversal"
                or any(
                    key in eligible
                    and nodes[key].kind not in {NodeKind.PATIENT, NodeKind.ENCOUNTER}
                    for key in p.node_ids
                )
            ]
            allowed = set(eligible)
            allowed.update(
                k
                for p in kept_paths
                if p.basis == "patient_reference_traversal"
                for k in p.node_ids
            )
            # Public paths remain external context, never assert patient applicability.
            allowed.update(
                k for p in kept_paths if p.basis == "reference_retrieval" for k in p.node_ids
            )
            for edge in edges.values():
                if edge.source_id in eligible and nodes[edge.target_id].patient_id is None:
                    allowed.add(edge.target_id)
            nodes = {k: v for k, v in nodes.items() if k in allowed}
            notices.append(
                "Patient time filters exclude unknown fact times; reference dates are separate."
            )
        edges = {
            k: v
            for k, v in edges.items()
            if v.source_id in nodes
            and v.target_id in nodes
            and (not request.relationships or v.kind.value in request.relationships)
        }
        if request.center:
            if request.center not in nodes:
                raise HTTPException(404, "node_not_in_authorized_graph")
            selected = {request.center}
            for _ in range(request.hops):
                frontier = set(selected)
                selected.update(
                    k
                    for edge in list(edges.values())
                    if edge.source_id in frontier or edge.target_id in frontier
                    for k in (edge.source_id, edge.target_id)
                )
            nodes = {k: v for k, v in nodes.items() if k in selected}
        if request.tiers:
            nodes = {k: v for k, v in nodes.items() if v.tier in request.tiers}
        ordered = _view_order(nodes, paths, request.center)
        truncated = (
            candidate_cap_reached
            or len(ordered) > request.limit
            or len(edges) > 600
            or len(paths) > 160
        )
        nodes = {k: nodes[k] for k in ordered[: request.limit]}
        edges = {k: v for k, v in edges.items() if v.source_id in nodes and v.target_id in nodes}
        edges = dict(list(sorted(edges.items(), key=lambda kv: str(kv[0])))[:600])
        path_priority = {
            "reference_retrieval": 0,
            "patient_retrieval_relationship": 1,
            "patient_reference_traversal": 2,
        }
        paths = sorted(
            (
                p
                for p in paths
                if set(p.node_ids) <= nodes.keys() and set(p.edge_ids) <= edges.keys()
            ),
            key=lambda p: (path_priority[p.basis], p.id),
        )[:160]
        output = []
        for node in nodes.values():
            props = normal(node.properties)
            label = (
                props.get("label")
                or props.get("display")
                or props.get("title")
                or props.get("code_display")
                or node.kind.value
            )
            if node.kind == NodeKind.EVIDENCE_CHUNK:
                details = reference_details.get(node.id, {})
                label = (
                    f"{details.get('title', label)} · "
                    f"{props.get('original_start_offset', '?')}-"
                    f"{props.get('original_end_offset', '?')}"
                )
            if node.kind == NodeKind.OBSERVATION:
                value = props.get("value_quantity", props.get("value_text", "not supplied"))
                label = f"{label}: {value} {props.get('value_unit', '')}"
            output.append(
                ExplorerNode(
                    id=node.id,
                    kind=node.kind.value,
                    tier=node.tier,
                    label=str(label),
                    assertion_type=node.assertion_type.value,
                    verification_status=node.verification_status.value,
                    event_time=str(normal(node.event_time)) if node.event_time else None,
                    source_artifact_id=node.source_artifact_id,
                    patient_source_id=node.source_artifact_id
                    if node.id in patient_projection.nodes
                    else None,
                    note_id=node.id if node.kind == NodeKind.CLINICAL_NOTE else None,
                    properties=props,
                    source_details=reference_details.get(node.id, {}),
                )
            )
        return GraphExploreResponse(
            patient_id=patient_id,
            synthetic=all(i.synthetic for i in snapshot.evidence.values()),
            status="empty"
            if not nodes
            else "degraded"
            if any("unavailable" in n for n in notices)
            else "available",
            nodes=output,
            edges=[
                ExplorerEdge(
                    id=e.id,
                    source=e.source_id,
                    target=e.target_id,
                    relationship_type=e.kind.value,
                    assertion_type=e.assertion_type.value,
                    verification_status=e.verification_status.value,
                    source_artifact_id=e.source_artifact_id,
                    provenance_id=e.provenance_id,
                    properties=normal(e.properties),
                )
                for e in edges.values()
            ],
            paths=paths,
            request=request,
            truncated=truncated,
            limitations=notices,
        )


def explorer_router(service: GraphExplorerService) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{patient_id}", tags=["graph explorer"])

    @router.post("/graph/explore", response_model=GraphExploreResponse)
    def explore(patient_id: UUID, request: GraphExploreRequest) -> GraphExploreResponse:
        try:
            return service.explore(patient_id, request)
        except ReferenceAccessDenied:
            raise HTTPException(403, "reference_corpus_access_denied") from None
        except (Neo4jError, ServiceUnavailable, SessionExpired, GraphScopeError):
            raise HTTPException(503, "graph_unavailable_or_inconsistent") from None

    return router
