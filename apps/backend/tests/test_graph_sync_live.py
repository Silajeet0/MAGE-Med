import os
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import FhirImportService
from mage_med_knowledge_graph import (
    GraphScopeError,
    Neo4jGraphRepository,
    create_neo4j_driver,
)

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"

pytestmark = pytest.mark.neo4j_smoke


def test_real_fhir_text_projection_is_idempotent_scoped_and_traceable(
    tmp_path: Path,
) -> None:
    if os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1":
        pytest.skip("set MAGE_MED_RUN_NEO4J_SMOKE=1 to run against real Neo4j")
    database_path = tmp_path / "graph-sync-live.db"
    database_url = f"sqlite:///{database_path}"
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(database_url)
    imported = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        FIXTURE.read_bytes(),
        original_filename=FIXTURE.name,
        source_locator="fixture://synthetic_patient_bundle.json",
        dataset_id="graph-sync-live",
        synthetic_seed=20261123,
    )
    patient_id = next(
        item.normalized_id for item in imported.resources if item.resource_type == "Patient"
    )
    note_id = next(
        item.normalized_id
        for item in imported.resources
        if item.resource_type == "DocumentReference"
    )
    assert patient_id is not None and note_id is not None

    driver = create_neo4j_driver(
        uri=os.getenv("MAGE_MED_NEO4J_URI", "bolt://localhost:7687"),
        username=os.getenv("MAGE_MED_NEO4J_USERNAME", "neo4j"),
        password=os.getenv("MAGE_MED_NEO4J_PASSWORD", "mage-med-local"),
        timeout_seconds=5.0,
    )
    database = os.getenv("MAGE_MED_NEO4J_DATABASE", "neo4j")
    repository = Neo4jGraphRepository(driver, database=database)
    service = GraphSyncService(engine, repository)
    try:
        first = service.synchronize(rebuild=True)
        second = service.synchronize(rebuild=True)
        assert first.node_count == second.node_count
        assert first.relationship_count == second.relationship_count
        projection, _, _ = service.build_projection()
        count_result = driver.execute_query(
            "MATCH (n:GraphEntity) WHERE n.id IN $ids RETURN count(DISTINCT n) AS node_count",
            parameters_={"ids": [str(item) for item in projection.nodes]},
            database_=database,
        )
        assert count_result.records[0]["node_count"] == second.node_count

        neighborhood = repository.get_patient_neighborhood(patient_id)
        assert {item["kind"] for item in neighborhood}.issuperset(
            {"Encounter", "Observation", "Condition", "Medication", "ClinicalNote"}
        )
        labs = repository.get_temporal_lab_facts(patient_id)
        assert labs[0]["code"] == "4548-4"
        assert labs[0]["value_unit"] == "%"
        conditions = repository.get_condition_history(patient_id)
        assert conditions[0]["code"] == "44054006"
        provenance = repository.get_note_provenance(patient_id, note_id)
        assert provenance["source_artifact_id"] == str(imported.source_artifact_id)
        assert provenance["sha256"] == imported.source_sha256
        graph_json = repository.get_graph_json(patient_id)
        from mage_med_backend.api_catalog import GraphView

        wire_graph = GraphView.model_validate(
            {"patient_id": patient_id, **graph_json, "limit": 200}
        )
        assert any(node.event_time is not None for node in wire_graph.nodes)
        assert any(item["kind"] == "Patient" for item in graph_json["nodes"])
        assert any(item["type"] == "DERIVED_FROM" for item in graph_json["links"])

        wrong_patient = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        with pytest.raises(GraphScopeError):
            repository.get_patient_neighborhood(wrong_patient)
        with pytest.raises(GraphScopeError):
            repository.get_note_provenance(wrong_patient, note_id)
    finally:
        driver.execute_query(
            "MATCH (n:TemporalPatientTier {patient_id: $patient_id}) DETACH DELETE n",
            parameters_={"patient_id": str(patient_id)},
            database_=database,
        )
        driver.execute_query(
            "MATCH (c:ClinicalConcept {projection_source: 'sqlite'}) "
            "WHERE NOT EXISTS { MATCH ()-[:MAPS_TO|MENTIONS_CONCEPT]->(c) } DETACH DELETE c",
            database_=database,
        )
        driver.execute_query(
            "MATCH (s:SourceArtifact {projection_source: 'sqlite'}) "
            "WHERE NOT EXISTS { MATCH ()-[:DERIVED_FROM]->(s) } DETACH DELETE s",
            database_=database,
        )
        driver.close()
        engine.dispose()


def test_shared_concept_graph_views_never_expose_another_patients_provenance(tmp_path):
    """Real projections with shared codes and disjoint patient source artifacts."""
    if os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1":
        pytest.skip("requires explicitly enabled isolated Neo4j")
    from uuid import uuid4

    from embedding_helpers import make_engine
    from mage_med_backend.config import Settings
    from mage_med_backend.retrieval.store import RetrievalStore

    namespace = uuid4().hex
    engine, scope = make_engine(tmp_path, dataset_id="provenance-a-" + namespace)
    import json

    original = FIXTURE.read_bytes()
    original_id = next(
        e["resource"]["id"]
        for e in json.loads(original)["entry"]
        if e["resource"]["resourceType"] == "Patient"
    )
    other = FhirImportService(engine, max_bytes=1048576).import_bytes(
        original.replace(original_id.encode(), str(uuid4()).encode()),
        original_filename=FIXTURE.name,
        source_locator="synthetic://scope-b",
        dataset_id="provenance-b-" + namespace,
        synthetic_seed=20261123,
    )
    second = next(r.normalized_id for r in other.resources if r.resource_type == "Patient")
    assert second is not None and second != scope.patient_id
    settings = Settings()
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    repository = Neo4jGraphRepository(driver, database=settings.neo4j_database)
    try:
        GraphSyncService(engine, repository).synchronize(patient_id=scope.patient_id)
        GraphSyncService(engine, repository).synchronize(patient_id=second)
        for patient in (scope.patient_id, second):
            allowed = {
                str(e.source.source_artifact_id)
                for e in RetrievalStore(engine).snapshot(patient).evidence.values()
            }
            graph = repository.get_graph_json(patient)
            assert graph["nodes"] and graph["links"]
            assert len(graph["nodes"]) == len({n["id"] for n in graph["nodes"]})
            assert all(n["source_artifact_id"] in allowed for n in graph["nodes"])
            assert all(n["id"] in allowed for n in graph["nodes"] if n["kind"] == "SourceArtifact")
            neighbors = repository.get_patient_neighborhood(patient)
            assert all(n["source_artifact_id"] in allowed for n in neighbors)
    finally:
        for patient in (scope.patient_id, second):
            driver.execute_query(
                "MATCH (n:TemporalPatientTier {patient_id:$p}) DETACH DELETE n",
                p=str(patient),
                database_=settings.neo4j_database,
            )
        driver.close()
        engine.dispose()


def test_shared_bundle_does_not_expose_another_patients_only_concept(tmp_path):
    if os.getenv("MAGE_MED_RUN_NEO4J_SMOKE") != "1":
        pytest.skip("requires explicitly enabled isolated Neo4j")
    import copy
    import json
    from uuid import uuid4

    from mage_med_backend.config import Settings

    document = json.loads(FIXTURE.read_bytes())
    other_patient = copy.deepcopy(
        next(e["resource"] for e in document["entry"] if e["resource"]["resourceType"] == "Patient")
    )
    other_patient["id"] = "synthetic-scope-b"
    condition = copy.deepcopy(
        next(
            e["resource"] for e in document["entry"] if e["resource"]["resourceType"] == "Condition"
        )
    )
    condition.update(
        id="synthetic-scope-b-condition",
        subject={"reference": "Patient/synthetic-scope-b"},
        code={"coding": [{"system": "urn:mage-med:synthetic-scope", "code": "scope-only-b"}]},
    )
    condition.pop("encounter", None)
    document["entry"].extend([{"resource": other_patient}, {"resource": condition}])
    database_url = "sqlite:///" + (tmp_path / "shared.sqlite").as_posix()
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(database_url)
    report = FhirImportService(engine, max_bytes=1048576).import_bytes(
        json.dumps(document).encode(),
        original_filename="shared-synthetic.json",
        source_locator="synthetic://shared-scope",
        dataset_id="shared-scope-" + uuid4().hex,
        synthetic_seed=20261123,
    )
    patients = [r.normalized_id for r in report.resources if r.resource_type == "Patient"]
    assert len(patients) == 2
    settings = Settings()
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=5,
    )
    repository = Neo4jGraphRepository(driver, database=settings.neo4j_database)
    service = GraphSyncService(engine, repository)
    try:
        for patient in patients:
            service.synchronize(patient_id=patient)
        projection, _, _ = service.build_projection(patient_id=patients[1])
        private = next(
            str(n.id)
            for n in projection.nodes.values()
            if n.properties.get("code") == "scope-only-b"
        )
        assert private not in {n["id"] for n in repository.get_graph_json(patients[0])["nodes"]}
        assert private not in {n["id"] for n in repository.get_patient_neighborhood(patients[0])}
        assert private in {n["id"] for n in repository.get_graph_json(patients[1])["nodes"]}
    finally:
        for patient in patients:
            driver.execute_query(
                "MATCH (n:TemporalPatientTier {patient_id:$p}) DETACH DELETE n",
                p=str(patient),
                database_=settings.neo4j_database,
            )
        driver.close()
        engine.dispose()
