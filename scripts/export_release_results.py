"""Publish only fixed safe R8 aggregate artifacts; never copy raw per-case records."""

import argparse
import hashlib
import json
from pathlib import Path

from mage_med_evaluation.r8_models import StudyRecipe, StudySettings

PUBLIC_FILES = (
    "summary.json",
    "metrics.csv",
    "environment.json",
    *(f"experiment_{experiment}.png" for experiment in "ABCDEFG"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, target = args.source.resolve(), args.output.resolve()
    metadata = json.loads((source / "metadata.json").read_bytes())
    result = json.loads((source / "result.json").read_bytes())
    if metadata.get("version") != "r8-2.0.2" or not result.get("analysis_only"):
        raise ValueError("requires_versioned_2_0_2_analysis")
    recipe = StudyRecipe.model_validate(metadata["tracking_recipe"]).model_dump(mode="json")
    settings = StudySettings.model_validate(metadata["settings"]).model_dump(mode="json")
    # The derived study retains the actual execution's environment in metadata.
    payloads = {
        name: (source / name).read_bytes() for name in PUBLIC_FILES if name != "environment.json"
    }
    payloads["environment.json"] = (json.dumps(metadata["environment"], indent=2) + "\n").encode()
    target.mkdir(parents=True, exist_ok=False)
    for name, body in payloads.items():
        (target / name).write_bytes(body)
    recipe = {
        "study": "r8-2.0.1",
        "analysis": "r8-2.0.2",
        "actual_observations": result["observations"],
        "derived_rows_are_not_new_samples": True,
        "recipe": recipe,
        "settings": settings,
        "historical_preservation": metadata["historical_preservation"],
        "source_study_sha256": metadata["source_study_sha256"],
        "files": {name: hashlib.sha256(body).hexdigest() for name, body in payloads.items()},
        "exclusions": (
            "no_sources_queries_drafts_citations_patient_ids_credentials_or_private_artifact_uris"
        ),
    }
    (target / "manifest.json").write_text(json.dumps(recipe, indent=2) + "\n", encoding="utf-8")
    readme = (
        "# R8 public aggregate results\n\n"
        "302 measured observations, one fictional patient/dependent fixtures. "
        "The2.0.2 analysis changes only patient graph diagnostics, not sample size.\n\n"
        "These are preserved2026-12-04 measurements, not a live run or clinical validation. "
        "See ../../EVALUATION_RESULTS.md for denominators, negative findings and limits. "
        "Original/private receipts and actual local MLflow stores remain outside Git.\n"
    )
    (target / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps({"status": "exported", "public_files": len(payloads), "output": str(target)}))


if __name__ == "__main__":
    main()
