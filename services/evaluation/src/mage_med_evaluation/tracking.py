"""Local MLflow metadata boundary. No arbitrary parameters, text, traces or uploads."""

import math
import os
import sqlite3
from pathlib import Path

from mage_med_evaluation.research_models import Observation, TrackingRecipe

# Set before importing MLflow; user clinical data must never enter hosted telemetry.
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
os.environ["DO_NOT_TRACK"] = "true"
os.environ["MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING"] = "false"
os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"

ARMS = {
    "llm_only",
    "vector_rag",
    "hybrid_graphrag",
    "temporal_graph",
    "non_temporal_graph",
    "with_verification",
    "without_verification",
    "with_harness",
    "without_harness",
    "full_workflow",
    "chest_xray",
    "live_gate",
    "setup",
}
METRICS = {
    "groundedness",
    "unsupported_claim_rate",
    "citation_correctness",
    "abstention_rate",
    "empty_response_rate",
    "inconsistent_abstention_rate",
    "evidence_retrieval_recall",
    "latency_ms",
    "retrieval_latency_ms",
    "generation_latency_ms",
    "failure_latency_ms",
    "temporal_correctness",
    "outdated_finding_rate",
    "contradiction_recall",
    "contradiction_precision",
    "unsupported_statement_rate",
    "incorrect_reference_rate",
    "release_rate",
    "task_completion",
    "invalid_tool_attempts",
    "invalid_tool_dispatches",
    "unauthorized_operations_executed",
    "execution_limit_violation_rate",
    "policy_denials",
    "workflow_completion_rate",
    "expected_outcome_rate",
    "tool_execution_count",
    "agent_failure_rate",
    "missing_modality_handled",
    "service_recovery_success",
}
COUNTS = {
    "asserted_claims",
    "exactly_supported_claims",
    "not_exactly_supported_claims",
    "citations",
    "correct_citations",
    "uncited_claims",
    "retrieved_sources",
    "prompt_tokens",
    "completion_tokens",
    "contradiction_tp",
    "contradiction_fp",
    "contradiction_fn",
    "released_statements",
    "unsupported_statements",
    "incorrect_references",
    "returned_sources",
    "temporally_valid",
    "outdated_sources",
    "future_sources",
    "unknown_time",
    "tool_executions",
    "probe_attempts",
    "outer_denials",
    "steps",
    "agent_started",
    "agent_finished",
}


def record(
    database: Path,
    artifact_root: Path,
    row: Observation,
    *,
    suite_sha256: str,
    settings_sha256: str,
    metadata_sha256: str,
    recipe: TrackingRecipe | None = None,
) -> dict[str, str]:
    """Whitelist fields; raw generation output can never reach this function."""
    try:
        if row.arm not in ARMS or not set(row.metrics) <= METRICS or not set(row.counts) <= COUNTS:
            raise ValueError("unapproved_tracking_fields")
        if not all(
            len(value) == 64 and set(value) <= set("0123456789abcdef")
            for value in (suite_sha256, settings_sha256, metadata_sha256)
        ):
            raise ValueError("invalid_tracking_hash")
        if database.is_file():
            with sqlite3.connect(
                "file:" + database.resolve().as_posix() + "?mode=ro", uri=True
            ) as connection:
                tables = {
                    r[0]
                    for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
            if tables & {"patients", "harness_workflows", "local_users"}:
                raise ValueError("clinical_store_cannot_be_tracking_destination")
        from mlflow import MlflowClient

        database = database.resolve()
        database.parent.mkdir(parents=True, exist_ok=True)
        artifact_root = artifact_root.resolve()
        artifact_root.mkdir(parents=True, exist_ok=True)
        client = MlflowClient(tracking_uri="sqlite:///" + database.as_posix())
        name = f"mage-med-research-exp-{row.experiment}"
        experiment = client.get_experiment_by_name(name)
        identifier = (
            experiment.experiment_id
            if experiment
            else client.create_experiment(name, artifact_location=artifact_root.as_uri())
        )
        run = client.create_run(
            identifier,
            tags={
                "evaluation_status": row.status,
                "synthetic": "true",
                "arm": row.arm,
                "scope": "software_research_pending_human_review",
            },
        )
        run_id = run.info.run_id
        for key, value in {
            "suite_sha256": suite_sha256,
            "settings_sha256": settings_sha256,
            "runtime_sha256": metadata_sha256,
            "case_sha256": __import__("hashlib").sha256(row.case_id.encode()).hexdigest(),
            "repeat": str(row.repeat),
            "execution_sha256": row.execution_sha256 or "unavailable",
            "trace_sha256": row.trace_sha256 or "not_applicable",
        }.items():
            client.log_param(run_id, key, value)
        if row.reason:
            # Reasons remain in the local typed results; only their digest is logged.
            client.set_tag(
                run_id,
                "reason_sha256",
                __import__("hashlib").sha256(row.reason.encode()).hexdigest(),
            )
        for key, value in row.metrics.items():
            if value is not None and math.isfinite(value):
                client.log_metric(run_id, key, value)
        for key, value in row.counts.items():
            client.log_metric(run_id, "count_" + key, float(value))
        # log_dict uploads only the already sanitized typed observation, not a directory.
        safe = row.model_dump(mode="json", exclude={"case_id", "reason"})
        client.log_dict(run_id, safe, "observation.json")
        if recipe is not None:
            safe_recipe = TrackingRecipe.model_validate(recipe.model_dump())
            client.log_dict(run_id, safe_recipe.model_dump(mode="json"), "reproducibility.json")
        client.set_terminated(run_id, status="FAILED" if row.status == "failed" else "FINISHED")
        assert client.get_run(run_id).data.params["suite_sha256"] == suite_sha256
        return {"status": "recorded", "run_id": run_id}
    except Exception:
        return {"status": "degraded", "reason": "mlflow_unavailable_or_write_failed"}
