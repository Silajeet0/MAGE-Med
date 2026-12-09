"""Stage selected immutable cohort indexes after the focused SQLite snapshot."""

import argparse
import json
import shutil
from pathlib import Path
from uuid import UUID

from mage_med_backend.dataset_pipeline import output_lock, save
from mage_med_evaluation.r8_backend import ROOT
from mage_med_ingestion.source_adapters import file_checksum


def copy_immutable(source: Path, target: Path) -> str:
    if source.is_symlink() or target.is_symlink():
        raise ValueError("index_symlink_forbidden")
    expected = file_checksum(source)
    if target.exists():
        if file_checksum(target) != expected:
            raise ValueError("conflicting_index_artifact")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    if file_checksum(target) != expected:
        raise ValueError("index_copy_checksum_mismatch")
    return expected


def stage(directory: Path) -> dict[str, str]:
    directory = directory.resolve(strict=True)
    if not directory.is_relative_to(ROOT / "var/evaluation"):
        raise ValueError("focused_output_must_be_isolated_evaluation_directory")
    source = ROOT / "data/processed/synthea-transfer-check"
    manifest = json.loads((directory / "manifest.json").read_bytes())
    source_name = str((source / "cohort.sqlite").relative_to(ROOT))
    if file_checksum(source / "cohort.sqlite") != manifest["sources"][source_name]:
        raise ValueError("frozen_cohort_changed")
    copied = {}
    with output_lock(directory / ".evaluation.lock"):
        for case in manifest["cases"]:
            patient = str(UUID(case["patient"]))
            origin = source / "indexes/patient" / patient
            if origin.is_symlink():
                raise ValueError("index_symlink_forbidden")
            for index in sorted(origin.iterdir()):
                if index.is_symlink() or not index.is_dir():
                    raise ValueError("unexpected_index_entry")
                identifier = str(UUID(index.name))
                for name in ("index.faiss", "manifest.json"):
                    relative = Path("patient") / patient / identifier / name
                    copied[str(relative)] = copy_immutable(
                        index / name, directory / "indexes" / relative
                    )
        save(
            directory / "staged-indexes.json",
            {
                "files": copied,
                "script_sha256": file_checksum(Path(__file__)),
                "source_database_sha256": manifest["sources"][source_name],
            },
        )
    return copied


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps({"status": "staged", "files": len(stage(args.output))}))


if __name__ == "__main__":
    main()
