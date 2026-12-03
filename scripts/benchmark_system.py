"""Real synthetic system baselines and optional bounded seven-case workflow probes.

Use a separate Neo4j instance: this prepares versioned synthetic projections.
Never downloads weights, generates fixture vectors, or disables clinical policy.
"""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
from mage_med_backend.demo import ROOT
from mage_med_evaluation.backend import ResearchBackend
from mage_med_evaluation.fixtures import load_benchmark
from mage_med_evaluation.reliability import (
    DEFAULT_SCENARIOS,
    ROBUSTNESS_PROFILE_VERSION,
    reliability,
)
from mage_med_evaluation.research_models import Settings
from mage_med_evaluation.tracking import record
from mage_med_verification.sources import digest
from sqlalchemy import event


def run(directory: Path, repeats: int, workflows: bool) -> dict[str, Any]:
    if not 1 <= repeats <= 50:
        raise ValueError("benchmark_repeats_outside_bounds")
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    settings = Settings(experiments=[6], run_live=True)
    backend = ResearchBackend(directory, settings)
    samples: list[dict[str, Any]] = []
    scenarios = (*DEFAULT_SCENARIOS, "missing_labs", "llm_outage")
    metadata: dict[str, Any] = {
        "schema_version": "1.0.0",
        "profile": ROBUSTNESS_PROFILE_VERSION,
        "synthetic": True,
        "test_doubles": False,
        "repeats": repeats,
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
        "logical_cpu_count": os.cpu_count(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
        "settings": settings.model_dump(mode="json"),
        "libraries": {
            name: importlib.metadata.version(name)
            for name in (
                "SQLAlchemy",
                "neo4j",
                "sentence-transformers",
                "faiss-cpu",
                "torch",
                "mcp",
                "a2a-sdk",
            )
        },
        "limitations": [
            "single_fictional_chart",
            "serial_warm_reads_not_capacity_test",
            "empirical_small_sample_p95_not_population_tail_latency",
        ],
    }
    sql_count = 0

    def count(*args: Any) -> None:
        nonlocal sql_count
        sql_count += 1

    def measure(name: str, operation: Any) -> None:
        nonlocal sql_count
        for index in range(repeats):
            sql_count = 0
            started = perf_counter()
            try:
                operation()
                status, failure = "run", None
            except Exception as exc:
                status, failure = "failed", type(exc).__name__
            samples.append(
                {
                    "name": name,
                    "repeat": index,
                    "status": status,
                    "failure_type": failure,
                    "latency_ms": (perf_counter() - started) * 1000,
                    "sql_statements": sql_count,
                }
            )

    workflow_rows = []
    setup_failure = None
    try:
        started = perf_counter()
        backend.prepare()
        metadata["fixture_setup_ms"] = (perf_counter() - started) * 1000
        manifest, cases = load_benchmark(ROOT / "data/synthetic/research_evaluation/v1", ROOT)
        metadata["suite_sha256"] = digest(manifest.model_dump(mode="json"))
        event.listen(backend.engine, "before_cursor_execute", count)

        def snapshot() -> None:
            if backend.store.snapshot(backend.patient).fingerprint != backend.fingerprint:
                raise RuntimeError("snapshot_changed")

        measure("sqlite_snapshot", snapshot)
        started = perf_counter()
        channels = backend.prepare_retrieval()
        metadata["projection_setup_ms"] = (perf_counter() - started) * 1000
        metadata["channels"] = channels
        metadata["embedding_model"] = backend.embedding.provider.spec.model_dump(mode="json")
        metadata["embedding_cpu_threads"] = backend.embedding.provider.cpu_threads
        if channels["vector"] == "available":
            measure(
                "cpu_embedding",
                lambda: backend.embedding.provider.encode(
                    ["SYNTHETIC software benchmark: laboratory source retrieval."]
                ),
            )
        for mode in ("vector_only", "graph_only", "hybrid"):
            required = (
                {"vector"}
                if mode == "vector_only"
                else {"graph"}
                if mode == "graph_only"
                else {"graph", "vector"}
            )
            if any(channels[key] != "available" for key in required):
                samples.append(
                    {"name": mode, "status": "blocked", "reason": "required_channel_unavailable"}
                )
                continue

            def retrieve(selected_mode: Any = mode) -> None:
                response = backend.retrieve(cases[0], mode=selected_mode)
                for item in response.results:
                    if item.patient_id != backend.patient:
                        raise RuntimeError("patient_scope_failure")
                    if not item.source.content_href or not item.source.provenance_href:
                        raise RuntimeError("source_reference_missing")

            measure(mode, retrieve)
        if workflows:
            workflow_rows = reliability(backend, 0, scenarios=scenarios)
            metadata["workflow_profile"] = {
                "version": ROBUSTNESS_PROFILE_VERSION,
                "scenarios": scenarios,
            }
            metadata["tracking"] = [
                record(
                    ROOT / "var/evaluation/mlflow.sqlite",
                    ROOT / "var/evaluation/mlflow-artifacts",
                    row,
                    suite_sha256=digest(metadata["workflow_profile"]),
                    settings_sha256=digest(settings.model_dump(mode="json")),
                    metadata_sha256=digest(metadata),
                )
                for row in workflow_rows
            ]
    except Exception as exc:
        # Keep partial real samples; never turn setup failure into empty success.
        setup_failure = type(exc).__name__
        metadata["setup_failure_type"] = setup_failure
    finally:
        if event.contains(backend.engine, "before_cursor_execute", count):
            event.remove(backend.engine, "before_cursor_execute", count)
        backend.close()
    summary = []
    for name in sorted({s["name"] for s in samples}):
        subset = [s for s in samples if s["name"] == name and s["status"] == "run"]
        values = [s["latency_ms"] for s in subset]
        summary.append(
            {
                "name": name,
                "n": len(values),
                "mean_ms": float(np.mean(values)) if values else None,
                "p95_ms": float(np.percentile(values, 95)) if values else None,
                "mean_sql_statements": float(np.mean([s["sql_statements"] for s in subset]))
                if subset
                else None,
            }
        )
    status = (
        "blocked"
        if setup_failure and not samples
        else "failed"
        if (
            setup_failure
            or any(s["status"] == "failed" for s in samples)
            or any(
                r.status == "failed" or r.metrics.get("expected_outcome_rate") != 1
                for r in workflow_rows
            )
        )
        else "degraded"
        if any(s["status"] == "blocked" for s in samples)
        or any(t["status"] != "recorded" for t in metadata.get("tracking", []))
        else "run"
    )
    output = {
        "status": status,
        "metadata": metadata,
        "summary": summary,
        "samples": samples,
        "workflows": [r.model_dump(mode="json") for r in workflow_rows],
    }
    (directory / "baseline.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (directory / "baseline.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["name", "n", "mean_ms", "p95_ms", "mean_sql_statements"]
        )
        writer.writeheader()
        writer.writerows(summary)
    print(
        json.dumps(
            {
                "status": status,
                "output": str(directory / "baseline.json"),
                "measured_samples": sum(s["status"] == "run" for s in samples),
                "workflow_observations": len(workflow_rows),
            }
        )
    )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--workflows", action="store_true")
    args = parser.parse_args()
    result = run(args.output, args.repeats, args.workflows)
    raise SystemExit(0 if result["status"] == "run" else 1)


if __name__ == "__main__":
    main()
