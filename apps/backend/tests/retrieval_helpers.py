"""Explicit isolated graph double; never satisfies live GraphRAG acceptance."""

from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.retrieval.store import normal
from mage_med_knowledge_graph import Neo4jGraphRepository
from neo4j.exceptions import ServiceUnavailable


class UnitGraph(Neo4jGraphRepository):
    def __init__(self, engine):
        self.engine = engine
        self.calls = 0
        self.unavailable = False
        self.corrupt = False
        self.extra_rows = []

    def expand_retrieval(self, patient_id, seed_ids, **kwargs):
        self.calls += 1
        if self.unavailable:
            raise ServiceUnavailable("explicit isolated test outage")
        projection, _, _ = GraphSyncService(self.engine, self).build_projection(
            patient_id=patient_id
        )
        rows = []
        for seed in seed_ids:
            for edge in projection.relationships.values():
                if seed not in {edge.source_id, edge.target_id}:
                    continue
                neighbor = edge.target_id if edge.source_id == seed else edge.source_id
                nodes = []
                for key in (seed, neighbor):
                    node = projection.nodes[key]
                    nodes.append(
                        normal(
                            {
                                **node.model_dump(exclude={"properties"}),
                                **node.properties,
                                "tier": node.tier,
                            }
                        )
                    )
                properties = normal(
                    {
                        "id": edge.id,
                        "schema_version": edge.schema_version,
                        "patient_id": patient_id,
                        "source_artifact_id": edge.source_artifact_id,
                        "provenance_id": edge.provenance_id,
                        "assertion_type": edge.assertion_type,
                        "verification_status": edge.verification_status,
                        "causal": False,
                        **edge.properties,
                    }
                )
                if self.corrupt:
                    properties["patient_id"] = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
                rows.append(
                    {
                        "seed_id": str(seed),
                        "nodes": nodes,
                        "relationships": [
                            {
                                "source": str(edge.source_id),
                                "target": str(edge.target_id),
                                "type": edge.kind.value,
                                "properties": properties,
                            }
                        ],
                    }
                )
        return (rows + self.extra_rows)[: kwargs["limit"]]
