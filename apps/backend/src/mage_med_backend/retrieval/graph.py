"""Verify actual Neo4j paths against the canonical deterministic projection."""

from typing import Any
from uuid import UUID

from mage_med_contracts.retrieval import RetrievedEvidence, RetrievedRelationship
from mage_med_retrieval.fusion import RankedHit

from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.retrieval.store import normal


def verified_paths(
    builder: GraphSyncService,
    patient_id: UUID,
    rows: list[dict[str, Any]],
    seeds: dict[UUID, float],
    eligible: dict[UUID, RetrievedEvidence],
) -> tuple[list[RankedHit], int]:
    projection, _, _ = builder.build_projection(patient_id=patient_id)
    hits: list[RankedHit] = []
    rejected = 0
    by_record: dict[UUID, list[RetrievedEvidence]] = {}
    for item in eligible.values():
        by_record.setdefault(item.source.document_id or item.source.record_id, []).append(item)
    for row in rows:
        try:
            seed = UUID(row["seed_id"])
            nodes = row["nodes"]
            edges = row["relationships"]
            if seed not in seeds or not 1 <= len(edges) <= 2 or len(nodes) != len(edges) + 1:
                raise ValueError("invalid path shape/seed")
            if UUID(nodes[0]["id"]) != seed:
                raise ValueError("path is not rooted at its seed")
            for actual in nodes:
                expected_node = projection.nodes[UUID(actual["id"])]
                expected = {
                    **expected_node.model_dump(mode="python", exclude={"properties"}),
                    **expected_node.properties,
                    "tier": expected_node.tier,
                }
                if expected_node.kind.value == "ClinicalConcept":
                    # Shared terminology nodes can acquire another source's display/provenance;
                    # the patient-owned MAPS_TO edge must still match in full below.
                    expected = {
                        key: value
                        for key, value in expected.items()
                        if key
                        in {
                            "id",
                            "kind",
                            "tier",
                            "patient_id",
                            "code_system",
                            "code",
                            "code_version",
                        }
                    }
                if any(normal(actual.get(key)) != normal(value) for key, value in expected.items()):
                    raise ValueError("stale or foreign graph node")
            relationships = []
            for position, actual in enumerate(edges):
                properties = actual["properties"]
                expected_edge = projection.relationships[UUID(properties["id"])]
                if {actual["source"], actual["target"]} != {
                    nodes[position]["id"],
                    nodes[position + 1]["id"],
                }:
                    raise ValueError("disconnected path")
                if (
                    actual["type"] != expected_edge.kind.value
                    or actual["source"] != str(expected_edge.source_id)
                    or actual["target"] != str(expected_edge.target_id)
                ):
                    raise ValueError("foreign graph edge endpoints")
                expected_properties = {
                    "id": expected_edge.id,
                    "schema_version": expected_edge.schema_version,
                    "patient_id": patient_id,
                    "source_artifact_id": expected_edge.source_artifact_id,
                    "provenance_id": expected_edge.provenance_id,
                    "assertion_type": expected_edge.assertion_type,
                    "verification_status": expected_edge.verification_status,
                    "causal": False,
                    **expected_edge.properties,
                }
                if any(
                    normal(properties.get(key)) != normal(value)
                    for key, value in expected_properties.items()
                ):
                    raise ValueError("stale or foreign graph edge provenance")
                relationships.append(
                    RetrievedRelationship(
                        relationship_id=expected_edge.id,
                        relationship_type=expected_edge.kind.value,
                        source_id=expected_edge.source_id,
                        target_id=expected_edge.target_id,
                        patient_id=patient_id,
                        source_artifact_id=expected_edge.source_artifact_id,
                        provenance_id=expected_edge.provenance_id,
                        assertion_type=expected_edge.assertion_type,
                        verification_status=expected_edge.verification_status,
                    )
                )
            for actual in nodes:
                # Encounters are context containers; clinical fact nodes must all
                # satisfy the same temporal/encounter gates as final evidence.
                if (
                    actual["kind"] in {"Observation", "Condition", "Medication", "ClinicalNote"}
                    and UUID(actual["id"]) not in by_record
                ):
                    break
            else:
                for actual in nodes:
                    for item in by_record.get(UUID(actual["id"]), []):
                        hits.append(RankedHit(item, seeds[seed] / len(edges), tuple(relationships)))
        except (KeyError, ValueError, TypeError):
            rejected += 1
    return hits, rejected
