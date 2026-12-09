"""Focused adapter guards; unit capabilities do not count as live protocol evidence."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import numpy as np
import pytest
from mage_med_evaluation.focused import should_run, study_case, verifier_rows
from mage_med_evaluation.r8_backend import StudyBackend, load_study
from mage_med_evaluation.r8_models import StudySettings
from mage_med_evaluation.r8_protocols import ProtocolSession


def test_resume_preserves_failures_and_caps_explicit_retry(tmp_path):
    passed = tmp_path / "passed.json"
    failed = tmp_path / "failed.json"
    passed.write_text(json.dumps([{"status": "run"}]))
    failed.write_text(json.dumps([{"status": "blocked"}]))
    original = failed.read_bytes()
    assert should_run([], False)
    assert not should_run([passed], True)
    assert not should_run([failed], False)
    assert should_run([failed], True)
    assert not should_run([failed, failed], True)
    assert failed.read_bytes() == original


def test_modality_candidates_filtered_before_vector_ranking(tmp_path, monkeypatch):
    backend = StudyBackend(tmp_path, StudySettings())
    try:
        backend.prepare()
        structured = [e for e in backend.catalog if e.structured_fact is not None]
        notes = [e for e in backend.catalog if e.content]
        backend.vector_ids = [e.evidence_id for e in structured + notes]
        backend.vector_index = SimpleNamespace(
            search=lambda _, n: (np.ones((1, n)), np.arange(n).reshape(1, -1))
        )
        monkeypatch.setattr(
            backend.embedding.provider,
            "encode",
            lambda _: SimpleNamespace(vectors=np.zeros((1, 384))),
        )
        case = (
            load_study()
            .cases[0]
            .model_copy(
                update={
                    "as_of": datetime(2030, 1, 1, tzinfo=UTC),
                    "date_from": None,
                }
            )
        )
        result, _ = backend.patient_search(
            case, "vector_only", modality="unstructured_clinical_text"
        )
        assert result and all(e.content is not None for e in result)
        assert {e.evidence_id for e in result} <= {e.evidence_id for e in notes}
        with pytest.raises(ValueError, match="invalid_evaluation_modality"):
            backend.patient_search(case, "vector_only", modality="imaging")
    finally:
        backend.close()


def test_expanded_verifier_probes_use_real_canonical_sources(tmp_path):
    backend = StudyBackend(tmp_path, StudySettings())
    try:
        backend.prepare()
        fact = next(e for e in backend.catalog if e.structured_fact)
        note = next(e for e in backend.catalog if e.content)
        case = {
            "case_id": "unit",
            "patient": str(backend.patient),
            "structured_gold": [str(fact.evidence_id)],
            "text_gold": [str(note.evidence_id)],
        }
        rows = verifier_rows(backend, case)
        gated = [r for r in rows if r.arm == "verified"]
        assert len(rows) == 12
        assert sum(r.counts["tp"] for r in gated) == 4
        assert sum(r.counts["tn"] for r in gated) == 2
        assert sum(r.counts["fp"] + r.counts["fn"] for r in gated) == 0
    finally:
        backend.close()


def test_protocol_uses_explicit_reference_scope_and_question():
    captured = {}

    class StopRequest(Exception):
        pass

    def post(path, *, json):
        captured.update(json)
        raise StopRequest

    session = ProtocolSession.__new__(ProtocolSession)
    session.backend = SimpleNamespace(patient="synthetic-unit")
    session.http = SimpleNamespace(post=post)
    case = study_case({"case_id": "unit", "query": "gingival disease"})
    with pytest.raises(StopRequest):
        session.workflow(
            case,
            0,
            "cold",
            reference_scope=("mesh-public", "snapshot"),
            question="Use supplied public reference context",
        )
    assert captured["reference_options"] == {
        "corpus_id": "mesh-public",
        "corpus_version": "snapshot",
        "mode": "hybrid",
    }
    assert captured["clinician_question"] == "Use supplied public reference context"


def test_index_staging_checks_replay_conflicts_and_preserves_source(tmp_path):
    from scripts.stage_focused_indexes import copy_immutable

    source = tmp_path / "source"
    target = tmp_path / "target"
    source.write_bytes(b"explicit unit artifact")
    checksum = copy_immutable(source, target)
    assert copy_immutable(source, target) == checksum
    target.write_bytes(b"conflicting unit artifact")
    with pytest.raises(ValueError, match="conflicting_index_artifact"):
        copy_immutable(source, target)
    assert source.read_bytes() == b"explicit unit artifact"
    link = tmp_path / "link"
    link.symlink_to(source)
    with pytest.raises(ValueError, match="index_symlink_forbidden"):
        copy_immutable(link, tmp_path / "new")


def test_expanded_encoder_batches_beyond_request_bound_and_preserves_order():
    from mage_med_evaluation.focused import encode_sources

    calls = []

    def encode(texts):
        assert len(texts) <= 128
        calls.append(len(texts))
        return SimpleNamespace(vectors=np.array([[float(t), 1.0] for t in texts], dtype=np.float32))

    vectors = encode_sources(
        SimpleNamespace(batch_size=16, encode=encode), list(map(str, range(300)))
    )
    assert sum(calls) == 300 and max(calls) == 16
    assert list(vectors[:, 0]) == list(range(300))


def test_reference_failure_does_not_suppress_remaining_patient_scenarios(tmp_path, monkeypatch):
    from mage_med_evaluation.research_models import Observation

    import scripts.finish_focused_workflows as followup

    class UnavailableReference:
        def __init__(self, backend):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def workflow(self, *args, **kwargs):
            raise RuntimeError("explicit unit prerequisite failure")

    calls = []

    def measured(backend, repeat, **kwargs):
        calls.extend(kwargs["scenarios"])
        return [
            Observation(experiment=6, arm="full_workflow", case_id=s, repeat=0, status="run")
            for s in kwargs["scenarios"]
        ]

    monkeypatch.setattr(followup, "ProtocolSession", UnavailableReference)
    monkeypatch.setattr(followup, "reliability", measured)
    case = {
        "case_id": "small",
        "query": "test",
        "references": [{"corpus_id": "mesh-test", "corpus_version": "1"}],
    }
    rows = followup.remaining(SimpleNamespace(directory=tmp_path), case)
    assert rows[0].status == "blocked"
    assert calls == ["healthy", "a2a_outage", "a2a_recovery"]
    assert len(rows) == 4
