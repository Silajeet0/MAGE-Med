"""R8 independent labels, denominators, eligibility and privacy. No model downloads."""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest
from mage_med_evaluation.r8_backend import ROOT, StudyBackend, load_study
from mage_med_evaluation.r8_correction import correct_study, graph_contribution
from mage_med_evaluation.r8_experiments import score_draft
from mage_med_evaluation.r8_exports import track, write_study
from mage_med_evaluation.r8_metrics import (
    descriptive_summary,
    empirical_latency,
    ranked_metrics,
    temporal_counts,
)
from mage_med_evaluation.r8_models import DraftClaim, StudyDraft, StudyObservation, StudySettings
from pydantic import ValidationError


def row(status="run", value=0.0, repeat=0):
    return StudyObservation(
        experiment="A",
        arm="patient_hybrid",
        case_id="same_question",
        repeat=repeat,
        status=status,
        metrics={"recall_at_k": value},
    )


def test_rank_denominators_missing_slots_duplicates_and_binary_ndcg():
    metrics, counts = ranked_metrics(["a", "a", "x"], {"a", "b"}, k=4, valid={"a", "x"})
    assert metrics["precision_at_k"] == 0.25 and metrics["recall_at_k"] == 0.5
    assert metrics["mrr"] == 1 and metrics["ndcg_at_k"] == pytest.approx(1 / (1 + 1 / np.log2(3)))
    assert counts == {"relevant": 2, "returned": 3, "relevant_returned": 1}
    empty, _ = ranked_metrics([], set(), k=4, valid=set())
    assert empty["recall_at_k"] is None and empty["source_validity"] is None


def test_temporal_observation_denominator_excludes_old_notes():
    old = datetime(2020, 1, 1, tzinfo=UTC)
    recent = datetime(2026, 1, 15, tzinfo=UTC)
    evidence = [
        SimpleNamespace(timestamp=old, source=SimpleNamespace(record_type="clinical_note_chunk")),
        SimpleNamespace(timestamp=old, source=SimpleNamespace(record_type="observation")),
        SimpleNamespace(timestamp=recent, source=SimpleNamespace(record_type="observation")),
    ]
    counts = temporal_counts(
        evidence, datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC)
    )
    assert counts["wrong_time"] == 2 and counts["outdated_observations"] == 1
    assert counts["observations"] == 2 and counts["returned"] == 3


def test_failed_undefined_samples_not_hidden_or_independent_patients():
    result = descriptive_summary(
        [row(), row("run", 1.0, 1), row("failed", None, 2), row("blocked", None, 3)]
    )[0]
    assert result["attempted"] == 4 and result["defined_observations"] == 2
    assert result["mean_of_case_means"] == 0.5 and result["patient_clusters"] == 1
    assert result["fixture_questions"] == 1 and result["ci95_low"] is None
    assert empirical_latency([1, 2])["empirical_p95_ms"] is None
    assert empirical_latency(list(range(20)))["empirical_p95_ms"] == 18


def test_generator_preserves_v1_and_source_authored_annotations(tmp_path):
    from scripts.generate_r8_fixtures import write

    write(tmp_path)
    assert (tmp_path / "manifest.json").read_bytes() == (
        ROOT / "data/synthetic/research_evaluation/v2/manifest.json"
    ).read_bytes()
    manifest = load_study()
    assert len(manifest.cases) == 10
    assert sum(c.split == "held_out_question" for c in manifest.cases) == 4
    for case in manifest.cases:
        for label in case.reference_sources:
            assert label.quote in (
                ROOT / f"data/reference/medlineplus-diabetes/1.0.0/documents/{label.document}.md"
            ).read_text(encoding="utf-8")


def test_contracts_reject_versions_windows_and_nonfinite_metrics():
    with pytest.raises(ValidationError):
        StudySettings(version="unknown")
    with pytest.raises(ValidationError):
        StudySettings(experiments=["A", "A"])
    with pytest.raises(ValidationError):
        row(value=float("nan"))
    with pytest.raises(ValidationError):
        StudyObservation(experiment="H", arm="x", case_id="x", repeat=0, status="run")


def test_source_identity_not_entailment_and_bad_links_counted_separately():
    draft = StudyDraft(
        claims=[
            DraftClaim(
                evidence_type="patient",
                text="Exact source quote.",
                citations=["pat:real", "ref:invented"],
            )
        ],
        abstain=False,
        uncertainty=[],
    )
    metrics, counts = score_draft(draft, {"pat:real": ["Exact source quote."]})
    assert metrics["source_citation_validity"] == 0.5 and counts["citations"] == 2
    assert metrics["clinically_unsupported_claim_rate"] is None
    paraphrase = draft.model_copy(
        update={
            "claims": [
                DraftClaim(evidence_type="patient", text="A paraphrase.", citations=["pat:real"])
            ]
        }
    )
    metrics, _ = score_draft(paraphrase, {"pat:real": ["Exact source quote."]})
    assert metrics["strict_excerpt_rate"] == 0 and metrics["source_identity_validity"] == 1


def test_telemetry_rejects_arbitrary_fields_before_client_access(tmp_path, monkeypatch):
    import mage_med_evaluation.r8_exports as exports

    def forbidden(*args):
        raise AssertionError("must reject before MLflow")

    monkeypatch.setattr(exports, "local_client", forbidden)
    result = track(tmp_path, row(), {"secret": "CANARY_PRIVATE"})
    assert result["status"] == "degraded" and not (tmp_path / "study-tracking.sqlite").exists()


def test_offline_exports_include_failed_rows_and_charts(tmp_path):
    write_study(tmp_path, [row(), row("failed", None, 1)], {"settings": {}})
    assert len(json.loads((tmp_path / "observations.json").read_bytes())) == 2
    assert len(json.loads((tmp_path / "failure_cases.json").read_bytes())) == 1
    assert len(list(tmp_path.glob("experiment_*.png"))) == 7


def test_all_source_vector_filters_before_topk_no_graph_fallback(tmp_path, monkeypatch):
    backend = StudyBackend(tmp_path, StudySettings())
    try:
        backend.prepare()
        case = next(c for c in load_study().cases if c.case_id == "prior_encounter_hba1c")
        backend.vector_ids = [e.evidence_id for e in backend.catalog]

        class UnitIndex:
            """Explicit unit index: ineligible high ranks precede eligible candidates."""

            def search(self, vectors, count):
                return np.ones((1, count), dtype=np.float32), np.arange(count).reshape(1, -1)

        backend.vector_index = UnitIndex()
        monkeypatch.setattr(
            backend.embedding.provider,
            "encode",
            lambda texts: SimpleNamespace(vectors=np.zeros((1, 384), dtype=np.float32)),
        )
        results, detail = backend.patient_search(case, "vector_only")
        gold, _, _ = backend.labels(case)
        assert gold <= {"pat:" + str(e.evidence_id) for e in results}
        assert detail["active_channels"] == ["vector"]
        monkeypatch.setattr(
            backend.retrieval,
            "retrieve",
            lambda *args: SimpleNamespace(
                methods=[SimpleNamespace(method="graph", status="unavailable")]
            ),
        )
        with pytest.raises(RuntimeError, match="graph_required_unavailable"):
            backend.patient_search(case, "graph_only")
    finally:
        backend.close()


def test_graph_adapter_preserves_real_relationships_through_refusion(tmp_path, monkeypatch):
    from mage_med_contracts.retrieval import RetrievedRelationship

    backend = StudyBackend(tmp_path, StudySettings())
    try:
        backend.prepare()
        evidence = backend.catalog[0]
        relationship = RetrievedRelationship(
            relationship_id=uuid4(),
            relationship_type="HAS_OBSERVATION",
            source_id=uuid4(),
            target_id=evidence.evidence_id,
            patient_id=backend.patient,
            source_artifact_id=evidence.source.source_artifact_id,
            provenance_id=uuid4(),
            assertion_type="observed",
            verification_status="unverified",
        )
        evidence = evidence.model_copy(
            update={"graph_relationships": [relationship], "retrieval_score": 1.0}
        )
        monkeypatch.setattr(
            backend.retrieval,
            "retrieve",
            lambda *args: SimpleNamespace(
                results=[evidence], methods=[SimpleNamespace(method="graph", status="available")]
            ),
        )
        result, detail = backend.patient_search(load_study().cases[0], "graph_only")
        assert result[0].graph_relationships == [relationship] and detail["graph_paths"] == 1
        assert result[0].evidence_id == evidence.evidence_id
        assert result[0].contributions[0].method == "graph"
    finally:
        backend.close()


def test_posthoc_graph_diagnostic_uses_recorded_channel_without_inventing_edges():
    receipt = {
        "patient_results": [
            {"contributions": [{"method": "graph"}], "graph_relationships": []},
            {"contributions": [{"method": "vector"}], "graph_relationships": []},
        ],
        "details": {"active_channels": ["graph", "vector"]},
    }
    assert graph_contribution(receipt) == 0.5
    receipt["details"]["active_channels"] = ["vector"]
    with pytest.raises(ValueError, match="without_executed_channel"):
        graph_contribution(receipt)


def test_correction_preserves_input_failed_rows_and_other_measurements(tmp_path, monkeypatch):
    import mage_med_evaluation.r8_correction as correction

    source, output = tmp_path / "source", tmp_path / "corrected"
    (source / "private").mkdir(parents=True)
    original = row().model_copy(
        update={
            "metric_version": "ranked-source-2.0.1",
            "metrics": {"graph_contribution_rate": 0.0, "recall_at_k": 0.5},
        }
    )
    failed = row("failed", None, 1)
    receipt = {
        "patient_results": [{"contributions": [{"method": "graph"}]}],
        "details": {"active_channels": ["graph"]},
    }
    files = {
        "observations.json": [original.model_dump(mode="json"), failed.model_dump(mode="json")],
        "result.json": {"status": "failed"},
        "metadata.json": {"version": "r8-2.0.1", "tracking_recipe": {}, "tracking": []},
        "private/retrieval-same_question-hybrid-0.json": receipt,
    }
    for name, value in files.items():
        (source / name).write_text(json.dumps(value), encoding="utf-8")
    before = {name: (source / name).read_bytes() for name in files}
    monkeypatch.setattr(correction, "track", lambda *args: {"status": "recorded", "run_id": "unit"})
    result = correct_study(source, output)
    saved = json.loads((output / "observations.json").read_bytes())
    assert result["status"] == "failed" and result["source_files_unchanged"]
    assert saved[0]["metrics"] == {"graph_contribution_rate": 1.0, "recall_at_k": 0.5}
    assert saved[1]["status"] == "failed" and saved[1]["metrics"]["recall_at_k"] is None
    assert all((source / name).read_bytes() == content for name, content in before.items())


def test_correction_cli_is_analysis_only_and_returns_its_actual_status(monkeypatch, capsys):
    import sys

    import mage_med_evaluation.r8_correction as correction
    from mage_med_evaluation.research_cli import main

    called = []

    def completed(source, output):
        called.append((source, output))
        return {"status": "run", "analysis_only": True}

    monkeypatch.setattr(correction, "correct_study", completed)
    arguments = ["research", "--suite", "r8", "--r8-correct-graph", "source", "--output", "new"]
    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises(SystemExit) as outcome:
        main()
    assert outcome.value.code == 0 and len(called) == 1
    assert json.loads(capsys.readouterr().out)["analysis_only"]
    monkeypatch.setattr(sys, "argv", [*arguments, "--live"])
    with pytest.raises(SystemExit) as denied:
        main()
    assert denied.value.code == 2 and len(called) == 1
