"""Technical metrics with explicit denominators and deterministic uncertainty."""

import math
from collections import defaultdict
from collections.abc import Sequence

import numpy as np

from mage_med_evaluation.research_models import Estimate, Observation, Summary


def ratio(numerator: int, denominator: int) -> float | None:
    if not 0 <= numerator <= denominator:
        raise ValueError("invalid_metric_counts")
    return numerator / denominator if denominator else None


def recall(expected: set[str], returned: set[str]) -> float | None:
    return ratio(len(expected & returned), len(expected))


def wilson(successes: int, total: int) -> Estimate:
    value = ratio(successes, total)
    if value is None:
        return Estimate(value=None, n=0, low=None, high=None, method="undefined_zero_denominator")
    z = 1.959963984540054
    center = (value + z * z / (2 * total)) / (1 + z * z / total)
    radius = (
        z
        * math.sqrt(value * (1 - value) / total + z * z / (4 * total * total))
        / (1 + z * z / total)
    )
    return Estimate(
        value=value,
        n=total,
        low=max(0, center - radius),
        high=min(1, center + radius),
        method="wilson_95",
    )


def bootstrap(
    values: Sequence[float], *, seed: int, samples: int, percentile: float | None = None
) -> Estimate:
    if not values:
        return Estimate(value=None, n=0, low=None, high=None, method="undefined_no_observations")
    data = np.asarray(values, dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("nonfinite_metric")
    rng = np.random.default_rng(seed)
    draws = data[rng.integers(0, len(data), (samples, len(data)))]
    statistics = (
        np.mean(draws, axis=1) if percentile is None else np.percentile(draws, percentile, axis=1)
    )
    value = float(np.mean(data) if percentile is None else np.percentile(data, percentile))
    return Estimate(
        value=value,
        n=len(data),
        low=float(np.percentile(statistics, 2.5)),
        high=float(np.percentile(statistics, 97.5)),
        method="case_bootstrap_95_exploratory"
        if len(data) > 1
        else "single_case_no_population_inference",
    )


def summarize(rows: list[Observation], *, seed: int, samples: int) -> list[Summary]:
    groups: dict[tuple[int, str], list[Observation]] = defaultdict(list)
    for row in rows:
        groups[row.experiment, row.arm].append(row)
    result = []
    for (experiment, arm), items in sorted(groups.items()):
        keys = sorted({key for row in items for key in row.metrics})
        for key in keys:
            # Repeated runs of one fixture are not independent clinical cases.
            by_case: dict[str, list[float]] = defaultdict(list)
            for row in items:
                value = row.metrics.get(key)
                if row.status == "run" and value is not None:
                    by_case[row.case_id].append(value)
            values = [sum(v) / len(v) for _, v in sorted(by_case.items())]
            estimate = bootstrap(values, seed=seed, samples=samples)
            if (
                key
                in {
                    "task_completion",
                    "execution_limit_violation_rate",
                    "workflow_completion_rate",
                    "expected_outcome_rate",
                    "service_recovery_success",
                    "missing_modality_handled",
                }
                and values
                and all(v in {0.0, 1.0} for v in values)
            ):
                estimate = wilson(int(sum(values)), len(values)).model_copy(
                    update={"method": "wilson_95_fixture_cases_exploratory"}
                )
            result.append(
                Summary(
                    experiment=experiment,
                    arm=arm,
                    metric=key,
                    estimate=estimate,
                    attempted=len(items),
                    run=sum(r.status == "run" for r in items),
                    failed=sum(r.status == "failed" for r in items),
                    blocked=sum(r.status in {"blocked", "not_run"} for r in items),
                )
            )
    return result
