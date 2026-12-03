from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from embedding_helpers import make_service
from mage_med_backend.clinical_data.service import ClinicalDataNotFound
from mage_med_backend.embeddings.service import EmbeddingNotFound
from mage_med_backend.persistence.models import ClinicalNoteRecord, ObservationRecord
from mage_med_backend.retrieval.service import RetrievalService
from mage_med_backend.retrieval.store import (
    RetrievalInputError,
    RetrievalSourceError,
    RetrievalStore,
)
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_contracts.retrieval import RetrievalRequest
from mage_med_retrieval.fusion import RankedHit, fuse
from retrieval_helpers import UnitGraph
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture
def retrieval(tmp_path):
    embeddings, engine, scope, provider = make_service(tmp_path)
    graph = UnitGraph(engine)
    service = RetrievalService(RetrievalStore(engine), embeddings, graph)
    yield service, engine, scope.patient_id, provider, graph
    engine.dispose()


def test_hybrid_links_both_modalities_and_preserves_all_channel_contributions(retrieval):
    service, _, patient_id, _, _ = retrieval
    index = service.embeddings.build(EmbeddingScope(kind="patient", patient_id=patient_id))
    request = RetrievalRequest(query="HbA1c penicillin synthetic", index_id=index.manifest.index_id)
    result = service.retrieve(patient_id, request)
    assert result.status == "available" and len(result.results) > 2
    assert {method for item in result.results for method in item.retrieval_methods} == {
        "structured",
        "keyword",
        "vector",
        "graph",
    }
    assert len({item.evidence_id for item in result.results}) == len(result.results)
    assert any(item.structured_fact for item in result.results)
    assert any(item.content for item in result.results)
    assert any(item.graph_relationships for item in result.results)
    assert all(
        item.source.source_verified and item.source.dataset_id and item.synthetic
        for item in result.results
    )
    again = service.retrieve(patient_id, request)
    assert [item.model_dump() for item in again.results] == [
        item.model_dump() for item in result.results
    ]
    assert (
        result.supporting == result.contradicting == []
        and result.stance_assessment == "not_performed"
    )


def test_modes_do_not_invoke_disallowed_retrievers(retrieval):
    service, _, patient_id, provider, graph = retrieval
    from mage_med_contracts.embeddings import EmbeddingScope

    service.embeddings.build(EmbeddingScope(kind="patient", patient_id=patient_id))
    before = provider.calls
    graph_only = service.retrieve(patient_id, RetrievalRequest(query="HbA1c", mode="graph_only"))
    assert provider.calls == before and graph.calls == 1
    assert all(item.retrieval_methods == ["graph"] for item in graph_only.results)
    vector = service.retrieve(patient_id, RetrievalRequest(query="HbA1c", mode="vector_only"))
    assert graph.calls == 1 and all(item.retrieval_methods == ["vector"] for item in vector.results)


def test_temporal_filtering_is_before_vector_top_k_and_graph_output(retrieval):
    service, engine, patient_id, _, _ = retrieval
    from mage_med_contracts.embeddings import EmbeddingScope

    with Session(engine) as session, session.begin():
        notes = session.scalars(
            select(ClinicalNoteRecord).order_by(ClinicalNoteRecord.internal_id)
        ).all()
        for note in notes:
            note.authored_at = datetime(2020, 1, 1, tzinfo=UTC)
            note.event_time = note.authored_at
        notes[-1].authored_at = datetime(2026, 1, 15, 9, tzinfo=UTC)
        notes[-1].event_time = notes[-1].authored_at
        eligible_note = UUID(notes[-1].internal_id)
    service.embeddings.build(EmbeddingScope(kind="patient", patient_id=patient_id))
    request = RetrievalRequest(
        query="synthetic",
        date_from=date(2026, 1, 15),
        date_to=date(2026, 1, 15),
        limits={"vector": 1},
    )
    result = service.retrieve(patient_id, request)
    vector_hits = [item for item in result.results if "vector" in item.retrieval_methods]
    assert len(vector_hits) == 1 and vector_hits[0].source.document_id == eligible_note
    assert all(
        item.timestamp is not None and str(item.timestamp).startswith("2026-01-15")
        for item in result.results
    )


def test_unknown_clinical_time_is_not_replaced_by_recorded_or_import_time(retrieval):
    service, engine, patient_id, _, _ = retrieval
    with Session(engine) as session, session.begin():
        observation = session.scalar(select(ObservationRecord))
        observation.event_time = observation.event_date = None
    request = RetrievalRequest(query="4548-4", mode="graph_only", date_from=date(2026, 1, 1))
    assert not any(
        item.source.record_type == "observation"
        for item in service.retrieve(patient_id, request).results
    )
    request = request.model_copy(update={"include_unknown_time": True})
    observations = [
        item
        for item in service.retrieve(patient_id, request).results
        if item.source.record_type == "observation"
    ]
    assert observations and observations[0].timestamp is None


def test_outages_and_stale_indexes_are_honest_and_graph_only_needs_no_weights(retrieval):
    service, _, patient_id, provider, graph = retrieval
    result = service.retrieve(patient_id, RetrievalRequest(query="HbA1c"))
    assert result.status == "degraded" and provider.calls == 0
    assert any(item.method == "vector" and item.status == "unavailable" for item in result.methods)
    graph.unavailable = True
    failed = service.retrieve(patient_id, RetrievalRequest(query="HbA1c", mode="graph_only"))
    assert failed.status == "unavailable" and failed.results == []


def test_foreign_graph_provenance_and_missing_patient_are_denied(retrieval):
    service, _, patient_id, provider, graph = retrieval
    graph.corrupt = True
    result = service.retrieve(patient_id, RetrievalRequest(query="HbA1c", mode="graph_only"))
    assert result.status == "degraded" and not result.results and result.rejected_graph_paths > 0
    assert "aaaaaaaa" not in result.model_dump_json()
    with pytest.raises(ClinicalDataNotFound):
        service.retrieve(UUID(int=123), RetrievalRequest(query="HbA1c"))
    with pytest.raises(EmbeddingNotFound):
        service.retrieve(patient_id, RetrievalRequest(query="HbA1c", index_id=UUID(int=123)))
    assert provider.calls == 0


def test_source_changes_during_inference_reject_results(retrieval):
    service, engine, patient_id, _, graph = retrieval
    original = graph.expand_retrieval

    def changing(*args, **kwargs):
        rows = original(*args, **kwargs)
        with Session(engine) as session, session.begin():
            observation = session.scalar(select(ObservationRecord))
            observation.value_text = "SYNTHETIC source change"
        return rows

    graph.expand_retrieval = changing
    with pytest.raises(RetrievalSourceError, match="changed"):
        service.retrieve(patient_id, RetrievalRequest(query="HbA1c", mode="graph_only"))


def test_scan_caps_and_deterministic_fusion_ties(retrieval):
    service, _, patient_id, _, _ = retrieval
    snapshot = service.store.snapshot(patient_id)
    candidates = list(snapshot.evidence.values())[:2]
    channels = {
        "keyword": [
            RankedHit(candidates[0], 2),
            RankedHit(candidates[1], 2),
            RankedHit(candidates[0], 1),
        ]
    }
    result = fuse(channels, RetrievalRequest(query="synthetic"))
    assert len(result) == 2 and str(result[0].evidence_id) < str(result[1].evidence_id)
    assert result[0].contributions[0].rank == 1
    service.store.max_records = 1
    with pytest.raises(RetrievalInputError, match="scan limit"):
        service.retrieve(patient_id, RetrievalRequest(query="HbA1c"))


def test_stale_vector_projection_is_reported_without_suppressing_verified_channels(retrieval):
    service, engine, patient_id, _, _ = retrieval
    service.embeddings.build(EmbeddingScope(kind="patient", patient_id=patient_id))
    with Session(engine) as session, session.begin():
        note = session.scalar(select(ClinicalNoteRecord))
        note.original_text += "\nSYNTHETIC source revision for stale-index testing."
    result = service.retrieve(patient_id, RetrievalRequest(query="4548-4 penicillin"))
    assert result.status == "degraded" and result.stale == ["vector:stale_or_incompatible_index"]
    assert result.results and all("vector" not in item.retrieval_methods for item in result.results)


def test_missing_model_after_build_does_not_reuse_stored_vectors_as_query_results(retrieval):
    from mage_med_retrieval.embedding import EmbeddingUnavailable

    service, _, patient_id, provider, _ = retrieval
    service.embeddings.build(EmbeddingScope(kind="patient", patient_id=patient_id))

    def unavailable(texts):
        raise EmbeddingUnavailable("isolated missing model test")

    provider.encode = unavailable
    result = service.retrieve(patient_id, RetrievalRequest(query="4548-4", mode="vector_only"))
    assert result.status == "unavailable" and not result.results
    assert result.methods[2].status == "unavailable"


def test_snapshot_provenance_queries_stay_bounded_and_cache_is_request_local(tmp_path):
    import json

    from mage_med_backend.importing import ClinicalTextService
    from mage_med_backend.persistence.models import SourceArtifactRecord
    from mage_med_contracts import SourceFormat
    from sqlalchemy import event, update

    _, engine, scope, _ = make_service(tmp_path)
    store = RetrievalStore(engine)
    statements = []

    def count(*args):
        statements.append(1)

    event.listen(engine, "before_cursor_execute", count)
    try:
        small = store.snapshot(scope.patient_id)
        first_count = len(statements)
        notes = {
            "notes": [
                {
                    "id": f"load-{i}",
                    "patient_id": str(scope.patient_id),
                    "note_type": "clinical_history",
                    "authored_at": "2026-01-15T09:00:00Z",
                    "text": "SYNTHETIC SYSTEM PERFORMANCE TEST. No clinical findings asserted.",
                }
                for i in range(50)
            ]
        }
        ClinicalTextService(
            engine,
            max_upload_bytes=1048576,
            max_note_bytes=262144,
            max_notes=100,
            chunk_characters=1000,
            chunk_overlap=100,
        ).import_bytes(
            json.dumps(notes).encode(),
            source_format=SourceFormat.JSON,
            original_filename="synthetic-load.json",
            source_locator="synthetic://load",
            dataset_id="snapshot-query-regression",
            dataset_version="1.0.0",
            synthetic=True,
            synthetic_seed=20261202,
        )
        statements.clear()
        large = store.snapshot(scope.patient_id)
        # Only the new source artifact/import adds reads; 50 notes/chunks do not.
        assert len(statements) <= first_count + 4
        assert len(large.evidence) >= len(small.evidence) + 50
        source = next(iter(small.evidence.values())).source
        with engine.begin() as connection:
            connection.execute(
                update(SourceArtifactRecord)
                .where(SourceArtifactRecord.internal_id == str(source.source_artifact_id))
                .values(sha256="a" * 64)
            )
        # Controlled fixture corruption must be visible to the NEXT transaction.
        changed = store.snapshot(scope.patient_id)
        assert changed.fingerprint != large.fingerprint
        assert any(e.source.artifact_sha256 == "a" * 64 for e in changed.evidence.values())
    finally:
        event.remove(engine, "before_cursor_execute", count)
        engine.dispose()
