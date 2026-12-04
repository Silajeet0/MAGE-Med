"""Prespecified ranked source metrics, independent of verifier and retriever labels."""

import math
from collections import defaultdict
from datetime import datetime
from statistics import mean, median

from mage_med_contracts.retrieval import RetrievedEvidence, boundary

from mage_med_evaluation.metrics import ratio
from mage_med_evaluation.r8_models import StudyObservation


def temporal_counts(
    evidence: list[RetrievedEvidence], start: datetime | None, end: datetime
) -> dict[str, int]:
    """Keep observation-only misuse separate from old notes and all-source timing."""
    counts = {
        "wrong_time": 0,
        "unknown_time": 0,
        "outdated_observations": 0,
        "observations": 0,
        "returned": len(evidence),
        "dated_sources": 0,
    }
    for item in evidence:
        observation = item.source.record_type == "observation"
        counts["observations"] += observation
        if item.timestamp is None:
            counts["unknown_time"] += 1
            continue
        counts["dated_sources"] += 1
        stamp = boundary(item.timestamp)
        old = start is not None and stamp < start
        counts["wrong_time"] += old or stamp > end
        counts["outdated_observations"] += observation and old
    return counts


def ranked_metrics(
    ranked: list[str], relevant: set[str], *, k: int, valid: set[str]
) -> tuple[dict[str, float | None], dict[str, int]]:
    """Binary relevance; missing result slots hurt P@k; duplicates earn credit once."""
    returned = ranked[:k]
    seen: set[str] = set()
    gains = []
    for source in returned:
        gains.append(int(source in relevant and source not in seen))
        seen.add(source)
    hits = sum(gains)
    dcg = sum(value / math.log2(i + 2) for i, value in enumerate(gains))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    first = next((1 / (i + 1) for i, gain in enumerate(gains) if gain), 0.0)
    return {
        "precision_at_k": hits / k,
        "recall_at_k": ratio(hits, len(relevant)),
        "mrr": first if relevant else None,
        "ndcg_at_k": dcg / ideal if ideal else None,
        "source_validity": ratio(sum(s in valid for s in returned), len(returned)),
    }, {"relevant": len(relevant), "returned": len(returned), "relevant_returned": hits}


def empirical_latency(values: list[float]) -> dict[str, float | int | None]:
    return {
        "n": len(values),
        "mean_ms": mean(values) if values else None,
        "median_ms": median(values) if values else None,
        "empirical_p95_ms": sorted(values)[math.ceil(0.95 * len(values)) - 1]
        if len(values) >= 20
        else None,
    }


def descriptive_summary(rows: list[StudyObservation]) -> list[dict[str, object]]:
    groups: dict[tuple[str, str], list[StudyObservation]] = defaultdict(list)
    for row in rows:
        groups[row.experiment, row.arm].append(row)
    summaries: list[dict[str, object]] = []
    for (experiment, arm), items in sorted(groups.items()):
        for metric in sorted({key for row in items for key in row.metrics}):
            include_failed = metric in {
                "generation_failure_rate",
                "structured_output_validity",
                "task_failure_rate",
                "workflow_completion",
                "review_readiness",
                "task_completion",
                "assertion_passed",
                "tracking_recorded",
                "latency_ms",
                "expected_failure_handled",
            }
            available = [
                r
                for r in items
                if r.metrics.get(metric) is not None
                and (r.status == "run" or (include_failed and r.status == "failed"))
            ]
            by_case: dict[str, list[float]] = defaultdict(list)
            for row in available:
                value = row.metrics[metric]
                assert value is not None
                by_case[row.case_id].append(value)
            summaries.append(
                {
                    "experiment": experiment,
                    "arm": arm,
                    "metric": metric,
                    "mean_of_case_means": mean(mean(v) for v in by_case.values())
                    if by_case
                    else None,
                    "attempted": len(items),
                    "run": sum(r.status == "run" for r in items),
                    "failed": sum(r.status == "failed" for r in items),
                    "blocked": sum(r.status == "blocked" for r in items),
                    "not_run": sum(r.status == "not_run" for r in items),
                    "not_applicable": sum(r.status == "not_applicable" for r in items),
                    "defined_observations": len(available),
                    "fixture_questions": len(by_case),
                    "patient_clusters": len({r.cluster for r in available}),
                    "ci95_low": None,
                    "ci95_high": None,
                    "uncertainty_method": "descriptive_only_dependent_synthetic_fixtures",
                }
            )
    return summaries
