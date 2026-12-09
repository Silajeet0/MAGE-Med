"""R8 extension of local MLflow and standalone reports; clinical content never uploaded."""

import csv
import json
import math
import os
import time
from collections import Counter
from pathlib import Path
from typing import Any

from mage_med_backend.operations.mlflow import local_client, require_local_artifacts
from mage_med_verification.sources import digest

from mage_med_evaluation.r8_metrics import descriptive_summary
from mage_med_evaluation.r8_models import EXPERIMENTS, StudyObservation, StudyRecipe
from mage_med_evaluation.r8_tracking_policy import ARMS, COUNTS, METRICS


def save_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )


def track(
    directory: Path, row: StudyObservation, recipe: dict[str, Any], *, focused: bool = False
) -> dict[str, str]:
    """No free-form bodies/case labels/source IDs/queries/artifact uploads cross boundary."""
    try:
        safe_recipe = StudyRecipe.model_validate(recipe).model_dump(mode="json")
        if row.arm not in ARMS or not set(row.metrics) <= METRICS or not set(row.counts) <= COUNTS:
            raise ValueError("unapproved_tracking_fields")
        client = local_client(
            directory / "study-tracking.sqlite", directory / "study-tracking-artifacts"
        )
        name = (
            "mage-med-"
            + ("focused-expanded-1.0.0" if focused else safe_recipe["version"])
            + "-"
            + row.experiment
        )
        experiment = client.get_experiment_by_name(name)
        identifier = (
            experiment.experiment_id
            if experiment
            else client.create_experiment(
                name, artifact_location=(directory / "study-tracking-artifacts").resolve().as_uri()
            )
        )
        run = client.create_run(
            identifier,
            tags={
                "synthetic": "true",
                "evaluation_status": row.status,
                "arm": row.arm,
                "metric_version": row.metric_version,
            },
        )
        require_local_artifacts(run.info.artifact_uri)
        run_id = run.info.run_id
        for key, value in {
            "recipe_sha256": digest(recipe),
            "case_sha256": digest(row.case_id),
            "repeat": str(row.repeat),
            "execution_sha256": row.execution_sha256 or "unavailable",
        }.items():
            client.log_param(run_id, key, value)
        # log_batch avoids dozens of synchronous database writes per observation.
        from mlflow.entities import Metric

        metrics = {
            **{k: v for k, v in row.metrics.items() if v is not None},
            **{"count_" + k: float(v) for k, v in row.counts.items()},
        }
        if any(not math.isfinite(v) for v in metrics.values()):
            raise ValueError("invalid_metric")
        client.log_batch(
            run_id,
            metrics=[Metric(k, v, int(time.time() * 1000), row.repeat) for k, v in metrics.items()],
        )
        client.log_dict(
            run_id,
            {
                "experiment": row.experiment,
                "status": row.status,
                "arm": row.arm,
                "metrics": row.metrics,
                "counts": row.counts,
                "case_sha256": digest(row.case_id),
                "recipe_sha256": digest(recipe),
            },
            "observation.json",
        )
        client.log_dict(run_id, safe_recipe, "reproducibility.json")
        client.set_terminated(run_id, status="FAILED" if row.status == "failed" else "FINISHED")
        if client.get_run(run_id).data.tags["evaluation_status"] != row.status:
            raise RuntimeError("tracking_readback_mismatch")
        return {"status": "recorded", "run_id": run_id}
    except Exception:
        return {"status": "degraded", "reason": "mlflow_unavailable_or_write_failed"}


def write_study(directory: Path, rows: list[StudyObservation], metadata: dict[str, Any]) -> None:
    summaries = descriptive_summary(rows)
    save_json(directory / "observations.json", [r.model_dump(mode="json") for r in rows])
    save_json(directory / "summary.json", summaries)
    save_json(directory / "metadata.json", metadata)
    deficits = [
        r.model_dump(mode="json")
        for r in rows
        if r.status != "run"
        or r.reason
        or any(
            v is not None and v > 0
            for k, v in r.metrics.items()
            if k
            in {
                "wrong_time_evidence_rate",
                "invalid_citation_rate",
                "attribution_error_rate",
                "unsupported_flags_rate",
                "incorrect_value_accepted",
            }
        )
    ]
    save_json(directory / "failure_cases.json", deficits)
    with (directory / "metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(summaries[0]) if summaries else ["experiment"]
        )
        writer.writeheader()
        writer.writerows(summaries)
    with (directory / "per_case.csv").open("w", encoding="utf-8", newline="") as stream:
        flat_writer = csv.writer(stream)
        flat_writer.writerow(
            ["experiment", "arm", "case_id", "repeat", "status", "reason", "metric", "value"]
        )
        for row in rows:
            for key, value in row.metrics.items() or [("no_measurement", None)]:
                flat_writer.writerow(
                    [
                        row.experiment,
                        row.arm,
                        row.case_id,
                        row.repeat,
                        row.status,
                        row.reason,
                        key,
                        value,
                    ]
                )
    os.environ.setdefault("MPLCONFIGDIR", str(directory / "plot-cache"))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for experiment in EXPERIMENTS:
        subset = [s for s in summaries if s["experiment"] == experiment]
        rates = [
            s
            for s in subset
            if s["metric"]
            in {
                "recall_at_k",
                "strict_excerpt_rate",
                "source_citation_validity",
                "task_completion",
                "detection_recall",
                "protocol_consistency",
                "review_readiness",
                "wrong_time_evidence_rate",
            }
            and s["mean_of_case_means"] is not None
        ]
        fig, ax = plt.subplots(figsize=(9, 4))
        if rates:
            ax.bar(range(len(rates)), [float(s["mean_of_case_means"]) for s in rates])  # type: ignore[arg-type]
            ax.set_xticks(
                range(len(rates)),
                [str(s["arm"]) + " / " + str(s["metric"]) for s in rates],
                rotation=35,
                ha="right",
                fontsize=7,
            )
            ax.set_ylim(0, 1.05)
        else:
            ax.text(
                0.5,
                0.5,
                "No defined rate measurements; see explicit statuses",
                ha="center",
                transform=ax.transAxes,
            )
        ax.set_title("R8 experiment " + experiment + " — dependent synthetic fixtures")
        fig.tight_layout()
        fig.savefig(directory / ("experiment_" + experiment + ".png"), dpi=140)
        plt.close(fig)
    lines = [
        "# R8 study " + str(metadata.get("version", "test")),
        "",
        "Research software evaluation; no clinical validity or patient-population inference.",
        "",
        "| Experiment | Actual statuses |",
        "| --- | --- |",
    ]
    for experiment in EXPERIMENTS:
        lines.append(
            f"| {experiment} | "
            f"{dict(Counter(r.status for r in rows if r.experiment == experiment))} |"
        )
    lines += [
        "",
        "## Descriptive measurements",
        "",
        (
            "No confidence intervals: questions/repeats share one chart; "
            "safety fixtures share sources."
        ),
        "",
        "| Exp | Arm | Metric | Case mean | Defined / attempted |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for item in summaries:
        lines.append(
            f"| {item['experiment']} | {item['arm']} | {item['metric']} | "
            f"{item['mean_of_case_means']} | {item['defined_observations']} / {item['attempted']} |"
        )
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
