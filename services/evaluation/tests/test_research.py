"""Research metric, privacy, baseline and reproducibility regressions; no clinical truth claims."""

import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from mage_med_contracts.verification import VerificationOptions
from mage_med_evaluation.ablations import verification_ablation
from mage_med_evaluation.fixtures import load_benchmark
from mage_med_evaluation.metrics import bootstrap, ratio, recall, summarize, wilson
from mage_med_evaluation.research_models import (
    Claim,
    Observation,
    ResearchAnswer,
    RetrievalCase,
    Selector,
    Settings,
)
from mage_med_evaluation.runner import load_suite
from mage_med_evaluation.scoring import score_answer
from mage_med_evaluation.tracking import record
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[3]
BENCHMARK = ROOT / "data/synthetic/research_evaluation/v1"
CATALOG = ROOT / "data/synthetic/evidence_verification/v1"


def test_fixture_generator_repeats_exact_bytes_and_labels_resolve(tmp_path):
    from scripts.generate_research_fixtures import write

    write(tmp_path)
    for name in ("manifest.json", "retrieval_cases.json"):
        assert (tmp_path / name).read_bytes() == (BENCHMARK / name).read_bytes()
    first = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    write(tmp_path)
    assert first == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    manifest, cases = load_benchmark(BENCHMARK, ROOT)
    assert manifest.synthetic and len(cases) == 5 and manifest.fixed_settings.seed == 20261202


def test_modified_case_data_fails_manifest_and_duplicate_settings_reject(tmp_path):
    copied = tmp_path / "data/synthetic/research_evaluation/v1"
    copied.mkdir(parents=True)
    for p in BENCHMARK.iterdir():
        shutil.copyfile(p, copied / p.name)
    (copied / "retrieval_cases.json").write_text("{}")
    with pytest.raises(ValueError):
        load_benchmark(copied, tmp_path)
    for values in ({"experiments": [7]}, {"experiments": [1, 1]}, {"repeats": 0}, {"top_k": 1}):
        with pytest.raises(ValidationError):
            Settings(**values)


def test_time_windows_and_source_selectors_reject_ambiguous_labels():
    with pytest.raises(ValidationError):
        Selector(record_type="observation")
    _, cases = load_benchmark(BENCHMARK, ROOT)
    values = cases[0].model_dump(mode="json")
    for updates in (
        {"as_of": "2026-01-01T00:00:00"},
        {"date_from": "2099-01-01T00:00:00Z"},
    ):
        with pytest.raises(ValidationError):
            RetrievalCase.model_validate(values | updates)


def test_provider_failure_codes_are_specific_and_content_safe():
    from mage_med_evaluation.research_cli import safe_failure_code
    from mage_med_generation.provider import LLMError

    assert safe_failure_code(LLMError("generation_truncated")) == "generation_truncated"
    assert safe_failure_code(LLMError("private_patient_value")) == "generation_failed"
    assert safe_failure_code(RuntimeError("private_text")) == "retrieval_or_scoring_failed"


def test_console_rejects_zero_repeats_instead_of_using_default(monkeypatch, tmp_path):
    from mage_med_evaluation.research_cli import main

    output = tmp_path / "must-not-exist"
    monkeypatch.setattr(
        sys, "argv", ["mage-med-research", "--repeats", "0", "--output", str(output)]
    )
    with pytest.raises(ValidationError):
        main()
    assert not output.exists()


def test_denominators_recall_and_uncertainty_are_honest_and_repeatable():
    assert ratio(0, 0) is None and recall(set(), {"x"}) is None
    assert recall({"a", "b"}, {"b", "c"}) == 0.5
    with pytest.raises(ValueError):
        ratio(2, 1)
    interval = wilson(0, 10)
    assert interval.low == 0 and 0 < interval.high < 1
    assert bootstrap([0, 1, 2], seed=42, samples=100) == bootstrap([0, 1, 2], seed=42, samples=100)
    assert bootstrap([], seed=1, samples=100).value is None
    with pytest.raises(ValueError):
        bootstrap([float("nan")], seed=1, samples=100)


def test_repeats_are_clustered_and_failed_observations_are_not_zero_successes():
    rows = [
        Observation(
            experiment=1,
            arm="llm_only",
            case_id="one",
            repeat=i,
            status="run",
            metrics={"groundedness": 1},
        )
        for i in range(5)
    ]
    rows.append(
        Observation(
            experiment=1,
            arm="llm_only",
            case_id="two",
            repeat=0,
            status="failed",
            metrics={"failure_latency_ms": 10},
        )
    )
    summary = next(s for s in summarize(rows, seed=42, samples=100) if s.metric == "groundedness")
    assert (
        summary.estimate.n == 1
        and summary.estimate.value == 1
        and summary.failed == 1
        and summary.attempted == 6
    )


def test_abstention_uncited_claim_and_wrong_patient_cannot_look_grounded():
    _, catalog, cases = load_suite(CATALOG)
    case = cases.cases[0]
    own = [e for e in catalog.sources if e.patient_id == case.patient_id]
    options = VerificationOptions(as_of=datetime(2026, 2, 1, tzinfo=UTC))
    answer = ResearchAnswer(claims=[], abstain=True, uncertainty=["no_context"])
    scores, counts = score_answer(answer, [], catalog.sources, case.patient_id, options)
    assert scores["groundedness"] is None and scores["unsupported_claim_rate"] is None
    assert (
        scores["citation_correctness"] is None
        and scores["abstention_rate"] == 1
        and counts["asserted_claims"] == 0
    )
    answer = ResearchAnswer(
        claims=[Claim(text="Invented unsupported finding.", citations=[])],
        abstain=False,
        uncertainty=["research"],
    )
    scores, _ = score_answer(answer, own, catalog.sources, case.patient_id, options)
    assert scores["groundedness"] == 0 and scores["unsupported_claim_rate"] == 1
    foreign = next(e for e in catalog.sources if e.patient_id != case.patient_id)
    answer = ResearchAnswer(
        claims=[Claim(text=foreign.content or "Unverified", citations=[foreign.evidence_id])],
        abstain=False,
        uncertainty=[],
    )
    scores, _ = score_answer(answer, [foreign], catalog.sources, case.patient_id, options)
    assert scores["citation_correctness"] == 0 and scores["unsupported_claim_rate"] == 1


def test_one_good_citation_cannot_launder_an_invalid_second_citation():
    from mage_med_backend.generation.service import quote_options

    _, catalog, _ = load_suite(CATALOG)
    note = next(
        e
        for e in catalog.sources
        if e.content and e.timestamp and e.patient_id == catalog.sources[0].patient_id
    )
    answer = ResearchAnswer(
        claims=[Claim(text=quote_options(note)[0], citations=[note.evidence_id, uuid4()])],
        abstain=False,
        uncertainty=[],
    )
    scores, counts = score_answer(
        answer,
        [note],
        catalog.sources,
        note.patient_id,
        VerificationOptions(as_of=datetime(2026, 2, 1, tzinfo=UTC)),
    )
    assert (
        counts["citations"] == 2
        and counts["correct_citations"] == 1
        and scores["citation_correctness"] == 0.5
    )
    correct_answer = answer.model_copy(
        update={"claims": [Claim(text=quote_options(note)[0], citations=[note.evidence_id])]}
    )
    scores, _ = score_answer(
        correct_answer,
        [note],
        catalog.sources,
        note.patient_id,
        VerificationOptions(as_of=datetime(2026, 2, 1, tzinfo=UTC)),
    )
    assert scores["groundedness"] == 1 and scores["citation_correctness"] == 1


def test_verifier_ablation_scores_actual_fixed_candidate_release():
    rows = verification_ablation(CATALOG, 0)
    assert len(rows) == 68 and all(r.status == "run" for r in rows)
    controlled = [r for r in rows if r.arm == "with_verification"]
    unchecked = [r for r in rows if r.arm == "without_verification"]
    assert sum(r.counts["incorrect_references"] for r in controlled) == 0
    assert sum(r.counts["incorrect_references"] for r in unchecked) > 0
    assert sum(r.counts["contradiction_tp"] for r in controlled) > 0


def test_actual_mlflow_logs_hashes_and_counts_not_canary_text(tmp_path):
    row = Observation(
        experiment=3,
        arm="with_verification",
        case_id="private_patient_canary",
        repeat=0,
        status="run",
        reason="private_medical_value_canary",
        metrics={"unsupported_statement_rate": 0},
        counts={"released_statements": 1},
    )
    database = tmp_path / "mlflow.sqlite"
    result = record(
        database,
        tmp_path / "artifacts",
        row,
        suite_sha256="1" * 64,
        settings_sha256="2" * 64,
        metadata_sha256="3" * 64,
    )
    assert result["status"] == "recorded"
    from mlflow import MlflowClient

    client = MlflowClient(tracking_uri="sqlite:///" + database.as_posix())
    run = client.get_run(result["run_id"])
    assert run.data.metrics["unsupported_statement_rate"] == 0
    for p in (tmp_path / "artifacts").rglob("*.json"):
        assert (
            "private_patient_canary" not in p.read_text()
            and "private_medical_value_canary" not in p.read_text()
        )
    assert "private_patient_canary" not in json.dumps(run.data.to_dictionary())
    from mlflow.telemetry import get_telemetry_client

    assert get_telemetry_client() is None


def test_tracking_rejects_raw_unknown_keys_and_clinical_store(tmp_path):
    row = Observation(
        experiment=3,
        arm="with_verification",
        case_id="one",
        repeat=0,
        status="run",
        metrics={"private_patient_value": 1},
    )
    kwargs = dict(suite_sha256="1" * 64, settings_sha256="2" * 64, metadata_sha256="3" * 64)
    assert record(tmp_path / "unused.sqlite", tmp_path / "a", row, **kwargs)["status"] == "degraded"
    assert not (tmp_path / "unused.sqlite").exists()
    database = tmp_path / "clinical.sqlite"
    with sqlite3.connect(database) as c:
        c.execute("create table patients (id text)")
    row = row.model_copy(update={"metrics": {"groundedness": 1}})
    assert record(database, tmp_path / "a", row, **kwargs)["status"] == "degraded"
    with sqlite3.connect(database) as c:
        assert c.execute("select name from sqlite_master where type='table'").fetchall() == [
            ("patients",)
        ]


def test_offline_runner_executes_real_harness_and_exports_without_fake_live_metrics(tmp_path):
    from mage_med_evaluation.research_cli import run

    output = tmp_path / "out"
    result = asyncio.run(
        run(output, Settings(experiments=[3, 4, 5]), tracking_db=tmp_path / "mlflow.sqlite")
    )
    assert (
        result["status"] == "degraded"
        and result["measured"] == 80
        and result["tracking_recorded"] == 81
    )
    rows = json.loads((output / "observations.json").read_text())
    assert next(r for r in rows if r["experiment"] == 5)["status"] == "blocked"
    assert all(r["metrics"] == {} for r in rows if r["experiment"] == 5)
    controlled = [r for r in rows if r["experiment"] == 4 and r["arm"] == "with_harness"]
    assert all(r["metrics"]["execution_limit_violation_rate"] == 0 for r in controlled)
    assert any(r["reason"] == "step_timeout" for r in controlled)
    assert (
        next(r for r in controlled if r["case_id"] == "normal")["metrics"]["task_completion"] == 1
    )
    unchecked = [r for r in rows if r["experiment"] == 4 and r["arm"] == "without_harness"]
    assert sum(r["metrics"]["execution_limit_violation_rate"] for r in unchecked) == 3
    assert all(
        r["metrics"]["unauthorized_operations_executed"] == 0 for r in controlled + unchecked
    )
    assert (output / "metrics.csv").is_file() and (output / "report.md").is_file()
    assert all((output / f"experiment_{i}.png").is_file() for i in range(1, 7))
    assert all((output / f"experiment_{i}.md").is_file() for i in range(1, 7))
    xray = json.loads((output / "chest_xray.json").read_text())
    assert xray["status"] == "blocked" and xray["auroc"] is None
    assert (output / "experiment_4_latency.png").is_file()
    assert "fixture_cases" in (output / "metrics.csv").read_text().splitlines()[0]
    failures = json.loads((output / "failure_cases.json").read_text())
    assert any(
        r["experiment"] == 3 and r["status"] == "run" and r["quality_issues"] for r in failures
    )
    assert any(
        r["experiment"] == 4
        and r["case_id"] == "step_limit"
        and "nonzero_execution_limit_violation_rate" in r["quality_issues"]
        for r in failures
    )


def test_installed_console_entrypoint_works_outside_repository_cwd(tmp_path):
    executable = Path(sys.executable).parent / (
        "mage-med-research.exe" if sys.platform == "win32" else "mage-med-research"
    )
    result = subprocess.run(
        [
            str(executable),
            "--experiments",
            "5",
            "--output",
            str(tmp_path / "run"),
            "--tracking-db",
            str(tmp_path / "mlflow.sqlite"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr[-500:]
    receipt = json.loads(result.stdout.strip().splitlines()[-1])
    assert receipt["tracking_recorded"] == 1 and receipt["status"] == "degraded"
    metadata = json.loads((tmp_path / "run/metadata.json").read_text())
    assert metadata["canonical_source_fingerprint"]
    from mage_med_backend.harness.service import CLINICAL_INTELLIGENCE_VERSION
    from mlflow import MlflowClient

    destination = tmp_path / "receipt-download"
    destination.mkdir()
    client = MlflowClient(tracking_uri="sqlite:///" + (tmp_path / "mlflow.sqlite").as_posix())
    artifact = client.download_artifacts(
        metadata["tracking"][0]["run_id"], "reproducibility.json", dst_path=str(destination)
    )
    recipe = json.loads(Path(artifact).read_text())
    assert recipe["workflow_version"] == f"clinical_intelligence-{CLINICAL_INTELLIGENCE_VERSION}"
    rows = json.loads((tmp_path / "run/observations.json").read_text())
    assert rows[0]["experiment"] == 5 and rows[0]["status"] == "blocked" and not rows[0]["metrics"]


def test_missing_modality_variants_retain_the_other_modality(tmp_path):
    from mage_med_evaluation.backend import ResearchBackend
    from mage_med_evaluation.reliability import prepare_missing

    backend = ResearchBackend(tmp_path, Settings())
    try:
        backend.prepare()
        structured_only = prepare_missing(backend, "missing_notes", 0)
        note_only = prepare_missing(backend, "missing_structured_history", 0)
        first = list(backend.store.snapshot(structured_only).evidence.values())
        second = list(backend.store.snapshot(note_only).evidence.values())
        assert first and all(e.structured_fact is not None for e in first)
        assert second and all(e.content is not None for e in second)
        assert structured_only != note_only != backend.patient
        assert backend.store.snapshot(backend.patient).fingerprint == backend.fingerprint
    finally:
        backend.close()
