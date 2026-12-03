"""Corpus-scoped reference projection and fixed, bounded cross-tier traversal."""

from typing import Any, cast
from uuid import UUID

from neo4j import Query

from mage_med_knowledge_graph.models import GraphNode, GraphRelation, NodeKind
from mage_med_knowledge_graph.repository import (
    GraphScopeError,
    Neo4jGraphRepository,
    _relation_query,
    _relationship_parameters,
)

REFERENCE_KINDS = {
    NodeKind.CLINICAL_CONCEPT,
    NodeKind.EVIDENCE_DOCUMENT,
    NodeKind.EVIDENCE_CHUNK,
    NodeKind.SOURCE_ARTIFACT,
}


class ReferenceGraphRepository(Neo4jGraphRepository):
    def corpus_paths(
        self, scope: UUID, seeds: list[UUID], *, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Real public concept expansion; no patient labels or patient edges in this query."""
        if not 1 <= limit <= 500 or len(seeds) > 16:
            raise GraphScopeError("reference_query_limit")
        query = Query(
            "MATCH expansion=(seed:ClinicalConcept {reference_scope:$scope})"
            "-[:ASSOCIATED_WITH|MAPS_TO*0..1]-(concept:ClinicalConcept {reference_scope:$scope}) "
            "WHERE seed.id IN $seeds AND all(n IN nodes(expansion) WHERE n.patient_id IS NULL "
            "AND n.reference_scope=$scope) AND all(r IN relationships(expansion) "
            "WHERE r.patient_id IS NULL AND r.reference_scope=$scope) "
            "MATCH (chunk:EvidenceChunk {reference_scope:$scope})"
            "-[mention:MENTIONS_CONCEPT {reference_scope:$scope}]->(concept) "
            "MATCH (chunk)-[derived:DERIVED_FROM {reference_scope:$scope}]->"
            "(doc:EvidenceDocument {reference_scope:$scope}) "
            "MATCH (doc)-[origin:DERIVED_FROM {reference_scope:$scope}]->"
            "(source:SourceArtifact {reference_scope:$scope}) "
            "WHERE all(n IN [chunk,doc,source] WHERE n.patient_id IS NULL) "
            "AND all(r IN [mention,derived,origin] WHERE r.patient_id IS NULL) "
            "RETURN [n IN nodes(expansion)+[chunk,doc,source] | properties(n)] AS nodes, "
            "[r IN relationships(expansion)+[mention,derived,origin] | "
            "{properties:properties(r), source:startNode(r).id,"
            "target:endNode(r).id,type:type(r)}] AS relationships "
            "ORDER BY size(relationships(expansion)), seed.id, concept.id, chunk.id LIMIT $limit",
            timeout=15,
        )
        result = self._driver.execute_query(
            query,
            parameters_={"scope": str(scope), "seeds": [str(v) for v in seeds], "limit": limit},
            database_=self._database,
            routing_="r",
        )
        return [dict(row) for row in cast(Any, result).records]

    def corpus_counts(self, scope: UUID) -> tuple[int, int]:
        result = self._driver.execute_query(
            Query(
                "MATCH (n:GraphEntity {reference_scope:$scope}) WHERE n.patient_id IS NULL "
                "OPTIONAL MATCH (n)-[r {reference_scope:$scope}]->"
                "(m:GraphEntity {reference_scope:$scope}) "
                "WHERE r.patient_id IS NULL AND m.patient_id IS NULL "
                "RETURN count(DISTINCT n) AS nodes,count(DISTINCT r) AS edges",
                timeout=15,
            ),
            parameters_={"scope": str(scope)},
            database_=self._database,
            routing_="r",
        )
        row = cast(Any, result).records[0]
        return int(row["nodes"]), int(row["edges"])

    def replace_reference_projection(
        self,
        scope: UUID,
        nodes: list[GraphNode],
        relationships: list[GraphRelation],
        *,
        patient_id: UUID | None = None,
        bridges: list[GraphRelation] | None = None,
    ) -> None:
        """Rebuild one corpus atomically; preserve patient nodes and other corpora/bridges."""
        ids = {n.id for n in nodes}
        if (
            not nodes
            or len(ids) != len(nodes)
            or len({r.id for r in relationships}) != len(relationships)
        ):
            raise GraphScopeError("duplicate_or_empty_reference_projection")
        if any(
            n.kind not in REFERENCE_KINDS
            or n.patient_id is not None
            or n.properties.get("reference_scope") != str(scope)
            for n in nodes
        ):
            raise GraphScopeError("reference_node_scope_mismatch")
        for edge in relationships:
            if (
                edge.patient_id is not None
                or edge.source_id not in ids
                or edge.target_id not in ids
                or edge.properties.get("reference_scope") != str(scope)
            ):
                raise GraphScopeError("reference_relationship_scope_mismatch")
        for bridge in bridges or []:
            if (
                patient_id is None
                or bridge.patient_id != patient_id
                or bridge.target_id not in ids
                or bridge.properties.get("reference_scope") != str(scope)
            ):
                raise GraphScopeError("reference_patient_bridge_scope_mismatch")

        def replace(tx: Any) -> None:
            if patient_id is not None:
                if (
                    tx.run(
                        "MATCH (p:Patient {id:$p, patient_id:$p}) RETURN p.id AS id",
                        p=str(patient_id),
                    ).single()
                    is None
                ):
                    raise GraphScopeError("patient_graph_scope_missing")
            # Do not detach-delete valid shared concepts: that would remove another
            # authorized patient's bridge during a corpus refresh.
            tx.run(
                "MATCH (a:GraphEntity {reference_scope:$scope})-[r]->"
                "(b:GraphEntity {reference_scope:$scope}) "
                "WHERE r.reference_scope=$scope AND r.patient_id IS NULL "
                "AND a.patient_id IS NULL AND b.patient_id IS NULL DELETE r",
                scope=str(scope),
            ).consume()
            tx.run(
                "MATCH (n:GraphEntity {reference_scope:$scope}) "
                "WHERE n.patient_id IS NULL AND NOT n:TemporalPatientTier "
                "AND NOT n:NonConfirmedInferenceTier AND NOT n.id IN $ids DETACH DELETE n",
                scope=str(scope),
                ids=[str(i) for i in ids],
            ).consume()
            self._write_projection(tx, nodes, relationships)
            if patient_id is not None:
                tx.run(
                    "MATCH ()-[r]->() WHERE r.reference_scope=$scope "
                    "AND r.patient_id=$patient DELETE r",
                    scope=str(scope),
                    patient=str(patient_id),
                ).consume()
            for edge in bridges or []:
                if tx.run(_relation_query(edge), _relationship_parameters(edge)).single() is None:
                    raise GraphScopeError("reference_bridge_patient_endpoint_missing")

        driver = cast(Any, self._driver)
        with driver.session(database=self._database) as session:
            session.execute_write(replace)

    def reference_paths(
        self, patient_id: UUID, scope: UUID, *, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Patient-owned prefix, followed only by a single explicit public corpus."""
        self._validate_limit(limit)
        self._require_patient_scope(patient_id)
        query = Query(
            "MATCH prefix=(p:Patient {id:$patient, patient_id:$patient})"
            "-[:HAS_ENCOUNTER|HAS_OBSERVATION|HAS_CONDITION|HAS_MEDICATION|HAS_NOTE*1..2]->"
            "(fact:TemporalPatientTier {patient_id:$patient}) "
            "WHERE all(n IN nodes(prefix) WHERE n.patient_id=$patient) "
            "AND all(r IN relationships(prefix) WHERE r.patient_id=$patient "
            "AND r.reference_scope IS NULL) "
            "MATCH (fact)-[bridge:MENTIONS_CONCEPT {patient_id:$patient, reference_scope:$scope}]->"
            "(concept:ClinicalConcept {reference_scope:$scope}) "
            "MATCH (chunk:EvidenceChunk {reference_scope:$scope})"
            "-[mention:MENTIONS_CONCEPT {reference_scope:$scope}]->(concept) "
            "MATCH (chunk)-[derived:DERIVED_FROM {reference_scope:$scope}]->"
            "(doc:EvidenceDocument {reference_scope:$scope}) "
            "MATCH (doc)-[origin:DERIVED_FROM {reference_scope:$scope}]->"
            "(source:SourceArtifact {reference_scope:$scope}) "
            "WHERE all(n IN [concept,chunk,doc,source] WHERE n.patient_id IS NULL) "
            "AND all(r IN [mention,derived,origin] WHERE r.patient_id IS NULL) "
            "RETURN [n IN nodes(prefix)+[concept,chunk,doc,source] | properties(n)] AS nodes, "
            "[r IN relationships(prefix)+[bridge,mention,derived,origin] | "
            "{properties:properties(r), source:startNode(r).id, "
            "target:endNode(r).id, type:type(r)}] AS relationships "
            "ORDER BY fact.id, concept.id, chunk.id LIMIT $limit",
            timeout=15,
        )
        result = self._driver.execute_query(
            query,
            parameters_={"patient": str(patient_id), "scope": str(scope), "limit": limit},
            database_=self._database,
            routing_="r",
        )
        return [dict(record) for record in cast(Any, result).records]
