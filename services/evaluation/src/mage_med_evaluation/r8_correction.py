"""Additive post-hoc diagnostic correction; never rerun or replace an experiment."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from mage_med_verification.sources import digest

from mage_med_evaluation.metrics import ratio
from mage_med_evaluation.r8_exports import save_json, track, write_study
from mage_med_evaluation.r8_models import StudyObservation


def graph_contribution(receipt: dict[str, Any]) -> float | None:
    """Graph membership survives the 2.0.1 adapter's dropped edge metadata."""
    results = receipt["patient_results"]
    active = receipt["details"]["active_channels"]
    if (
        any(
            contribution["method"] == "graph"
            for item in results
            for contribution in item["contributions"]
        )
        and "graph" not in active
    ):
        raise ValueError("graph_membership_without_executed_channel")
    return ratio(
        sum(any(c["method"] == "graph" for c in item["contributions"]) for item in results),
        len(results),
    )


def correct_study(source: Path, directory: Path) -> dict[str, Any]:
    """Replay saved A membership only, preserve measured ranks/latencies and all failures."""
    source, directory = source.resolve(), directory.resolve()
    if source == directory or source in directory.parents or directory in source.parents:
        raise ValueError("correction_requires_separate_output_directory")
    result = json.loads((source / "result.json").read_bytes())
    metadata = json.loads((source / "metadata.json").read_bytes())
    if metadata["version"] != "r8-2.0.1":
        raise ValueError("correction_only_accepts_executed_2_0_1")
    originals = [
        StudyObservation.model_validate(item)
        for item in json.loads((source / "observations.json").read_bytes())
    ]
    directory.mkdir(parents=True, exist_ok=False)
    # Hash the complete input tree before creating a new tracking database.
    preserved = {
        p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in source.rglob("*")
        if p.is_file()
    }
    rows, changes = [], []
    for original in originals:
        row = original.model_copy(deep=True, update={"metric_version": "ranked-source-2.0.2"})
        if row.experiment == "A" and row.arm.startswith("patient_") and row.status == "run":
            mode = row.arm.removeprefix("patient_")
            name = f"private/retrieval-{row.case_id}-{mode}-{row.repeat}.json"
            receipt = json.loads((source / name).read_bytes())
            old = row.metrics["graph_contribution_rate"]
            row.metrics["graph_contribution_rate"] = graph_contribution(receipt)
            changes.append(
                {
                    "case_id": row.case_id,
                    "arm": row.arm,
                    "repeat": row.repeat,
                    "old": old,
                    "corrected": row.metrics["graph_contribution_rate"],
                    "receipt": name,
                    "receipt_sha256": preserved[name],
                }
            )
        rows.append(row)
    recipe = {
        **metadata["tracking_recipe"],
        "version": "r8-2.0.2",
        "metric_version": "ranked-source-2.0.2",
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_study_sha256": digest(preserved),
    }
    metadata = {
        **metadata,
        "version": "r8-2.0.2",
        "analysis_only": True,
        "source_study": str(source),
        "source_study_sha256": digest(preserved),
        "source_tracking": metadata["tracking"],
        "tracking_recipe": recipe,
        "correction": {
            "metric": "patient_graph_contribution_rate",
            "cause": "evaluation_refusion_dropped_validated_relationship_metadata",
            "meaning": "fraction_of_returned_sources_with_real_graph_channel_contribution",
            "unchanged": "retrieval_ranks_ids_gold_scores_latencies_generation_protocols_statuses",
            "no_new_experimental_execution": True,
            "changes": changes,
        },
    }
    metadata["tracking"] = [track(directory, row, recipe) for row in rows]
    changed = [
        name
        for name, expected in preserved.items()
        if not (source / name).is_file()
        or hashlib.sha256((source / name).read_bytes()).hexdigest() != expected
    ]
    metadata["correction"]["source_files_changed"] = changed
    save_json(directory / "input-preservation.json", preserved)
    save_json(directory / "correction.json", metadata["correction"])
    write_study(directory, rows, metadata)
    corrected = {
        "status": "failed"
        if changed
        else "blocked"
        if any(t["status"] != "recorded" for t in metadata["tracking"])
        else result["status"],
        "counts": dict(Counter(r.status for r in rows)),
        "observations": len(rows),
        "tracking_recorded": sum(t["status"] == "recorded" for t in metadata["tracking"]),
        "analysis_only": True,
        "source_files_unchanged": not changed,
        "corrected_diagnostics": len(changes),
        "output": str(directory),
    }
    save_json(directory / "result.json", corrected)
    return corrected
