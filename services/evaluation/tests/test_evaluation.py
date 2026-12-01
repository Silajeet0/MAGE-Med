import json
import shutil
from pathlib import Path

import pytest
from mage_med_evaluation.runner import evaluate, load_suite

from scripts.generate_verification_fixtures import write_fixtures

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "data/synthetic/evidence_verification/v1"


def test_regeneration_is_byte_repeatable_and_matches_committed_version(tmp_path):
    write_fixtures(tmp_path)
    before = {
        name: (tmp_path / name).read_bytes()
        for name in ("manifest.json", "sources.json", "cases.json")
    }
    write_fixtures(tmp_path)
    for name, data in before.items():
        assert (tmp_path / name).read_bytes() == data == (FIXTURES / name).read_bytes()


def test_actual_evaluation_matches_all_labeled_outcomes_and_is_repeatable():
    first, second = evaluate(FIXTURES), evaluate(FIXTURES)
    assert first["status"] == "run" and first["case_count"] == 34
    assert first["matched_expected_outcomes"] == 34 and first["failed_cases"] == 0
    assert first["results"] == second["results"]
    assert first["clinical_performance"] == "not_evaluated"


def test_tampered_fixture_fails_checksum_validation(tmp_path):
    for source in FIXTURES.glob("*.json"):
        shutil.copyfile(source, tmp_path / source.name)
    (tmp_path / "cases.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        load_suite(tmp_path)


def test_wrong_labels_produce_a_failed_run_not_fabricated_success(tmp_path):
    import hashlib

    for source in FIXTURES.glob("*.json"):
        shutil.copyfile(source, tmp_path / source.name)
    cases = json.loads((tmp_path / "cases.json").read_text(encoding="utf-8"))
    cases["cases"][0]["expected"]["outcome"] = "rejected"
    payload = json.dumps(cases).encode()
    (tmp_path / "cases.json").write_bytes(payload)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["cases.json"] = hashlib.sha256(payload).hexdigest()
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    report = evaluate(tmp_path)
    assert report["status"] == "failed" and report["failed_cases"] == 1
