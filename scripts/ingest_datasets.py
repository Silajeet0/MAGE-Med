"""Ingest local Synthea FHIR/linked notes, MedlinePlus topics and MeSH descriptors."""

import argparse
import json
from pathlib import Path

from mage_med_backend.dataset_pipeline import ROOT, DatasetOptions, run_datasets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/processed/datasets")
    parser.add_argument(
        "--graph-uri",
        required=True,
        help="Dedicated empty Neo4j for first import; reuse for resume",
    )
    parser.add_argument(
        "--patient-limit", type=int, help="Bound verification; omit for all patient Bundles"
    )
    parser.add_argument(
        "--reference-limit", type=int, help="Bound records per reference source; omit for all"
    )
    parser.add_argument(
        "--synthetic-seed", type=int, help="Required if Synthea metadata has no unambiguous seed"
    )
    args = parser.parse_args()
    try:
        report = run_datasets(
            DatasetOptions(
                args.source_root,
                args.output_dir,
                args.graph_uri,
                args.patient_limit,
                args.reference_limit,
                args.synthetic_seed,
            )
        )
    except (ValueError, OSError) as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "error_code": "invalid_configuration_or_output_binding",
                }
            )
        )
        raise SystemExit(1) from None
    print(
        json.dumps(
            {
                "status": report["status"],
                "step_counts": report["step_counts"],
                "receipt": report["receipt"],
            }
        )
    )
    raise SystemExit(0 if report["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
