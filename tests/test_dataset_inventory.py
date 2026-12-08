"""Inventory rejects ambiguous identities and never requires optional exports."""

import json
from pathlib import Path

import pytest
from mage_med_backend.dataset_inventory import representative_patients, scan_dataset

from scripts.ingest_synthea import ROOT, _output_path, parser, run


def bundle(root: Path, name: str = "a.json", patient: str = "synthetic-a") -> Path:
    fhir = root / "fhir"
    fhir.mkdir(exist_ok=True)
    path = fhir / name
    path.write_text(
        json.dumps(
            {
                "resourceType": "Bundle",
                "type": "collection",
                "entry": [
                    {
                        "fullUrl": f"urn:uuid:{patient}",
                        "resource": {"resourceType": "Patient", "id": patient, "gender": "female"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_optional_directories_and_deterministic_selection(tmp_path: Path) -> None:
    bundle(tmp_path)
    bundle(tmp_path, "b.json", "synthetic-b")
    inventory = scan_dataset(tmp_path)
    assert inventory.csv_validation["status"] == "unavailable_optional"
    assert len(inventory.patients) == 2
    assert representative_patients(inventory.patients, 1)[0].patient_id == "synthetic-a"
    assert len(representative_patients(inventory.patients, None)) == 2
    assert inventory.quality["missing_resources"]["DocumentReference"] == 2
    assert inventory.population()["patient_count"] == 2


def test_duplicate_patient_replay_conflict_and_csv_validation(tmp_path: Path) -> None:
    path = bundle(tmp_path)
    (path.parent / "replay.json").write_bytes(path.read_bytes())
    inventory = scan_dataset(tmp_path)
    assert len(inventory.patients) == 1 and not inventory.errors
    changed = json.loads(path.read_bytes())
    changed["entry"][0]["resource"]["gender"] = "male"
    (path.parent / "different.json").write_text(json.dumps(changed), encoding="utf-8")
    (tmp_path / "csv").mkdir()
    (tmp_path / "csv/patients.csv").write_text("Id\nwrong-synthetic-id\n", encoding="utf-8")
    inventory = scan_dataset(tmp_path)
    assert inventory.errors
    assert inventory.csv_validation["status"] == "mismatch"
    assert inventory.csv_validation["imported_from_csv"] == 0


def test_embedded_notes_are_inspected_before_standalone_exports(tmp_path: Path) -> None:
    path = bundle(tmp_path)
    payload = json.loads(path.read_bytes())
    payload["entry"].append(
        {
            "resource": {
                "resourceType": "DocumentReference",
                "id": "synthetic-note",
                "subject": {"reference": "urn:uuid:synthetic-a"},
                "content": [{"attachment": {"contentType": "text/plain", "data": "U1lOVEhFVElD"}}],
            }
        }
    )
    path.write_text(json.dumps(payload), encoding="utf-8")
    (tmp_path / "clinical_notes").mkdir()
    note = tmp_path / "clinical_notes/note.txt"
    note.write_bytes(b"SYNTHETIC")
    before = note.read_bytes()
    inventory = scan_dataset(tmp_path)
    assert inventory.quality["attachments"]["embedded_base64_utf8"] == 1
    assert inventory.quality["standalone_notes"]["exact_embedded_matches"] == 1
    assert inventory.quality["references"]["patient_link_verified"] == 1
    assert note.read_bytes() == before


@pytest.mark.parametrize("path", [ROOT, ROOT / "data/raw", ROOT / ".git/objects"])
def test_output_cannot_overlap_originals_or_repository(path: Path) -> None:
    with pytest.raises(ValueError, match="output_must_be_separate"):
        _output_path(path, [ROOT / "data/raw/synthea"])


def test_interrupted_validation_cannot_report_success(tmp_path: Path, monkeypatch) -> None:
    dataset = tmp_path / "source"
    dataset.mkdir()
    bundle(dataset)

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr("scripts.ingest_synthea._import_selected", interrupted)
    args = parser().parse_args(
        [
            "--dataset-dir",
            str(dataset),
            "--output-dir",
            str(tmp_path / "processed"),
            "--manifest-dir",
            str(tmp_path / "manifests"),
            "--synthetic-seed",
            "43",
            "--dry-run",
        ]
    )
    report = run(args)
    assert report["status"] == "failed"
    assert report["statistics"]["unattempted_files"] == 1
    assert report["statistics"]["validated_files"] == 0
    assert report["batch_error_type"] == "KeyboardInterrupt"
    assert not (tmp_path / "processed/cohort.sqlite").exists()


def test_existing_unbound_database_is_never_adopted(tmp_path: Path) -> None:
    dataset = tmp_path / "source"
    dataset.mkdir()
    bundle(dataset)
    output = tmp_path / "processed"
    output.mkdir()
    database = output / "cohort.sqlite"
    database.write_bytes(b"Existing store must remain untouched")
    args = parser().parse_args(["--dataset-dir", str(dataset), "--output-dir", str(output)])
    with pytest.raises(ValueError, match="refusing_unbound_existing_database"):
        run(args)
    assert database.read_bytes() == b"Existing store must remain untouched"
