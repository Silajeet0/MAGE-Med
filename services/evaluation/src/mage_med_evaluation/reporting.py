"""Standalone tables, charts and research report from sanitized measured rows only."""

import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from mage_med_evaluation.metrics import bootstrap
from mage_med_evaluation.research_models import Observation, Summary


def quality_issues(row: Observation) -> list[str]:
    """Flag measured deficits without relabeling safe denials or execution status."""
    issues = []
    for metric in (
        "unsupported_claim_rate",
        "unsupported_statement_rate",
        "incorrect_reference_rate",
        "execution_limit_violation_rate",
        "unauthorized_operations_executed",
        "invalid_tool_dispatches",
    ):
        value = row.metrics.get(metric)
        if value is not None and value > 0:
            issues.append("nonzero_" + metric)
    for metric in (
        "groundedness",
        "citation_correctness",
        "evidence_retrieval_recall",
        "temporal_correctness",
        "contradiction_recall",
        "expected_outcome_rate",
    ):
        value = row.metrics.get(metric)
        if value is not None and value < 1:
            issues.append("incomplete_" + metric)
    if row.counts.get("uncited_claims", 0):
        issues.append("missing_citations")
    return issues


def write_report(
    directory: Path, rows: list[Observation], summaries: list[Summary], metadata: dict[str, Any]
) -> None:
    def save(name: str, value: Any) -> None:
        (directory / name).write_text(
            json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
        )

    settings = metadata.get("settings", {})
    latency: list[dict[str, Any]] = []
    for experiment, arm in sorted({(r.experiment, r.arm) for r in rows}):
        for cohort in ("all", "completed", "safe_failure") if experiment == 6 else ("all",):
            clustered: dict[str, list[float]] = {}
            for row in rows:
                value = row.metrics.get("latency_ms")
                if (row.experiment, row.arm, row.status) != (
                    experiment,
                    arm,
                    "run",
                ) or value is None:
                    continue
                completed = row.metrics.get("workflow_completion_rate") == 1
                if (cohort == "completed" and not completed) or (
                    cohort == "safe_failure" and completed
                ):
                    continue
                clustered.setdefault(row.case_id, []).append(value)
            values = [sum(v) / len(v) for v in clustered.values()]
            if not values:
                continue
            latency.append(
                {
                    "experiment": experiment,
                    "arm": arm,
                    "cohort": cohort,
                    "average_ms": bootstrap(
                        values,
                        seed=settings.get("seed", 20261202),
                        samples=settings.get("bootstrap_samples", 2000),
                    ).model_dump(),
                    "p95_ms": bootstrap(
                        values,
                        seed=settings.get("seed", 20261202),
                        samples=settings.get("bootstrap_samples", 2000),
                        percentile=95,
                    ).model_dump(),
                }
            )
    metadata["latency_distribution"] = {
        r["arm"]: {"average_ms": r["average_ms"], "p95_ms": r["p95_ms"]}
        for r in latency
        if r["experiment"] == 6 and r["cohort"] == "all"
    }
    metadata["latency_cohorts"] = latency
    save("latency.json", latency)
    if any(r.experiment == 5 for r in rows):
        save(
            "chest_xray.json",
            {
                "status": "blocked",
                "reason": "compatible_labeled_dataset_and_pretrained_model_unavailable",
                "model": None,
                "dataset": None,
                "supported_prediction_tasks": None,
                "per_label_performance": None,
                "auroc": None,
                "model_limitations": [
                    "No model identity, task mapping, weights or license supplied."
                ],
                "dataset_limitations": ["No compatible labeled held-out dataset supplied."],
            },
        )
    save("observations.json", [r.model_dump(mode="json") for r in rows])
    save("summary.json", [s.model_dump(mode="json") for s in summaries])
    save("metadata.json", metadata)
    failed = [
        r.model_dump(mode="json") | {"quality_issues": quality_issues(r)}
        for r in rows
        if r.status != "run" or r.reason is not None or quality_issues(r)
    ]
    save("failure_cases.json", failed)
    with (directory / "metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        output = csv.writer(stream)
        output.writerow(
            [
                "experiment",
                "arm",
                "metric",
                "value",
                "ci95_low",
                "ci95_high",
                "fixture_cases",
                "attempted",
                "run",
                "failed",
                "blocked",
                "uncertainty_method",
            ]
        )
        for s in summaries:
            e = s.estimate
            output.writerow(
                [
                    s.experiment,
                    s.arm,
                    s.metric,
                    e.value,
                    e.low,
                    e.high,
                    e.n,
                    s.attempted,
                    s.run,
                    s.failed,
                    s.blocked,
                    e.method,
                ]
            )
    lines = [
        "# MAGE-Med measured research evaluation",
        "",
        (
            "Synthetic software benchmark; patient evidence is not external guideline "
            "knowledge. No clinical validation, medical factual entailment or superiority"
            " claim. All generation is quarantined pending human review."
        ),
        "",
        "## Execution coverage",
        "",
        "| Experiment | Status | Observations |",
        "| --- | --- | --- |",
    ]
    for experiment in range(1, 7):
        subset = [r for r in rows if r.experiment == experiment]
        counts = Counter(r.status for r in subset)
        lines.append(
            f"| {experiment} | "
            + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
            + f" | {len(subset)} |"
        )
    lines += [
        "",
        "## Measured estimates",
        "",
        "| Exp | Arm | Metric | Mean | 95% interval | Cases |",
        "| --- | --- | --- | ---: | --- | ---: |",
    ]
    for s in summaries:
        e = s.estimate
        displayed_value = "undefined" if e.value is None else f"{e.value:.5g}"
        interval = "not estimable" if e.low is None else f"[{e.low:.5g}, {e.high:.5g}]"
        lines.append(
            f"| {s.experiment} | {s.arm} | {s.metric} | {displayed_value} | {interval} | {e.n} |"
        )
    lines += [
        "",
        "## Latency distributions",
        "",
        "Means and p95 below summarize fixture-case mean latencies across repeats. "
        "Tiny samples and shared fixtures do not establish population tail latency.",
        "",
        "| Exp | Arm | Cohort | Mean ms | p95 ms | Fixture cases |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for item in latency:
        lines.append(
            f"| {item['experiment']} | {item['arm']} | {item['cohort']} | "
            f"{item['average_ms']['value']:.5g} | {item['p95_ms']['value']:.5g} | "
            f"{item['average_ms']['n']} |"
        )
    lines += [
        "",
        "## Interpretation limits and hypotheses",
        "",
        (
            "- Groundedness and unsupported-claim rates measure deterministic source "
            "correspondence, not clinical truth or semantic factual entailment. No LLM "
            "judge is used."
        ),
        (
            "- Zero-claim abstentions have undefined groundedness/citation/unsupported "
            "rates; abstention and empty-response rates are shown separately. Failed and "
            "blocked calls never become zero-quality successes."
        ),
        (
            "- Experiment 3 is a fixed-candidate release/verification ablation, not a new"
            " clinical generation model. The post-hoc audit is excluded from arm latency."
            " Expected contradiction labels are versioned independently."
        ),
        (
            "- Experiment 4 runs actual Clinical Context logic over read-only synthetic "
            "fixture capabilities. It measures fixed adversarial schedules, not "
            "autonomous LLM tool-selection quality or MCP throughput. Both arms retain "
            "outer patient isolation and write denial."
        ),
        (
            "- Experiment 6 uses genuine MCP/A2A and the full three-agent workflow. "
            "Successful completion means AWAITING_REVIEW, never clinician acceptance. "
            "Expected safe failures count toward handling correctness, not successful "
            "synthesis. Recovery is a fresh request after restoring a service, not "
            "resuming a failed task."
        ),
        (
            "- Experiment 5 is blocked: no identified pretrained chest X-ray model, "
            "compatible labeled public dataset, task mapping, weight checksum or license "
            "was supplied. No imaging workflow/model is invented or added to the two-"
            "modality clinical application."
        ),
        (
            "- Bootstrap intervals cluster repeated observations by fixture case. Cases "
            "share a single fictional patient/chart; even different questions are "
            "dependent. Intervals are exploratory, and one-case intervals do not "
            "establish population uncertainty. No statistical significance or clinical "
            "generalization claim is made."
        ),
        (
            "- Latency includes arm execution only (retrieval/inference where "
            "applicable); fixture preparation, warmup, post-hoc scoring and MLflow writes"
            " are excluded. Protocol/workflow latency includes its verification and "
            "polling. Hardware/cache and library versions are recorded."
        ),
        (
            "- Hypotheses for larger independent studies: retrieval may improve source "
            "support, temporal filters may reduce stale findings, verification may reject"
            " invalid releases and harness controls may bound execution. These remain "
            "hypotheses unless directly supported by the measured table, and this toy "
            "benchmark cannot establish clinical benefit."
        ),
        "",
        "## Failure and unavailable cases",
        "",
        "Rows include execution errors, expected safe denials and measured metric deficits. "
        "A metric deficit does not change a completed measurement's run status. "
        "These are software checks, not medical outcome labels.",
        "",
        "| Exp | Arm | Case | Status | Reason |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in failed:
        lines.append(
            f"| {r['experiment']} | {r['arm']} | {r['case_id']} | {r['status']} | "
            f"{r['reason'] or ', '.join(r['quality_issues']) or 'execution_failed'} |"
        )
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for experiment in range(1, 7):
        subset = [r for r in rows if r.experiment == experiment]
        experiment_lines = [
            f"# Experiment {experiment}",
            "",
            "Synthetic software measurements only. See report.md for metric definitions, "
            "uncertainty limits and hypotheses. Missing prerequisites are not zero scores.",
            "",
            "Coverage: " + json.dumps(dict(Counter(r.status for r in subset)), sort_keys=True),
            "",
            "| Arm | Metric | Mean | 95% interval | Fixture cases |",
            "| --- | --- | ---: | --- | ---: |",
        ]
        for summary in summaries:
            if summary.experiment != experiment:
                continue
            estimate = summary.estimate
            experiment_lines.append(
                f"| {summary.arm} | {summary.metric} | {estimate.value} | "
                f"[{estimate.low}, {estimate.high}] | {estimate.n} |"
            )
        experiment_lines += ["", "Failures, blocks and safe-denial outcomes:", ""]
        experiment_lines.extend(
            f"- {r.arm}/{r.case_id}: {r.status}, "
            f"{r.reason or ', '.join(quality_issues(r)) or 'execution_failed'}"
            for r in subset
            if r.status != "run" or r.reason is not None or quality_issues(r)
        )
        (directory / f"experiment_{experiment}.md").write_text(
            "\n".join(experiment_lines) + "\n", encoding="utf-8", newline="\n"
        )
    os.environ.setdefault("MPLCONFIGDIR", str((directory / "plot-cache").resolve()))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for experiment in range(1, 7):
        selected = [
            s
            for s in summaries
            if s.experiment == experiment
            and s.estimate.value is not None
            and s.metric
            in {
                "groundedness",
                "evidence_retrieval_recall",
                "temporal_correctness",
                "unsupported_statement_rate",
                "contradiction_recall",
                "task_completion",
                "execution_limit_violation_rate",
                "workflow_completion_rate",
                "expected_outcome_rate",
                "latency_ms",
            }
        ]
        figure, axes = plt.subplots(figsize=(10, max(3, len(selected) * 0.35)))
        if selected:
            labels = [f"{s.arm}: {s.metric}" for s in selected]
            values = [float(s.estimate.value or 0) for s in selected]
            # Latencies have separate units; do not mix them into a rates chart.
            if any(s.metric != "latency_ms" for s in selected):
                selected = [s for s in selected if s.metric != "latency_ms"]
                labels = [f"{s.arm}: {s.metric}" for s in selected]
                values = [float(s.estimate.value or 0) for s in selected]
            errors = [
                [max(0, (s.estimate.value or 0) - (s.estimate.low or 0)) for s in selected],
                [max(0, (s.estimate.high or 0) - (s.estimate.value or 0)) for s in selected],
            ]
            axes.barh(labels, values, xerr=errors, capsize=3, color="#216c75")
            axes.set_xlabel("Observed metric value (rate unless labelled latency_ms)")
        else:
            axes.text(
                0.5,
                0.5,
                "No measured values: blocked / not run / undefined",
                ha="center",
                va="center",
                transform=axes.transAxes,
            )
            axes.set_xticks([])
            axes.set_yticks([])
        axes.set_title(f"Experiment {experiment} — synthetic software research")
        figure.tight_layout()
        figure.savefig(directory / f"experiment_{experiment}.png", dpi=150)
        plt.close(figure)
    for experiment in sorted({item["experiment"] for item in latency}):
        selected_latency = [item for item in latency if item["experiment"] == experiment]
        figure, axes = plt.subplots(figsize=(10, max(3, len(selected_latency) * 0.7)))
        positions = list(range(len(selected_latency)))
        axes.barh(
            [p - 0.18 for p in positions],
            [item["average_ms"]["value"] for item in selected_latency],
            height=0.35,
            label="Mean",
        )
        axes.barh(
            [p + 0.18 for p in positions],
            [item["p95_ms"]["value"] for item in selected_latency],
            height=0.35,
            label="p95",
        )
        axes.set_yticks(
            positions, [f"{item['arm']}: {item['cohort']}" for item in selected_latency]
        )
        axes.set_xlabel("Milliseconds; fixture-case means across repeats")
        axes.set_title(f"Experiment {experiment} latency — exploratory synthetic sample")
        axes.legend()
        figure.tight_layout()
        figure.savefig(directory / f"experiment_{experiment}_latency.png", dpi=150)
        plt.close(figure)
    checksums = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in directory.iterdir()
        if p.is_file() and p.name != "artifacts.sha256.json"
    }
    save("artifacts.sha256.json", checksums)
