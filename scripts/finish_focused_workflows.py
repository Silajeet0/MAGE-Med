"""Run only four workflows left unexecuted after the first reference precondition failure."""

import argparse
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from httpx2 import HTTPStatusError
from mage_med_backend.dataset_pipeline import output_lock, save
from mage_med_evaluation.focused import AS_OF, ExpandedBackend, source_hashes, study_case
from mage_med_evaluation.r8_models import StudyObservation, StudySettings
from mage_med_evaluation.r8_protocols import ProtocolSession
from mage_med_evaluation.reliability import reliability
from mage_med_ingestion.source_adapters import file_checksum


def remaining(backend: ExpandedBackend, case: dict[str, Any]) -> list[StudyObservation]:
    rows = []
    started = perf_counter()
    scope = next(s for s in case["references"] if s["corpus_id"].startswith("mesh-"))
    try:
        with ProtocolSession(backend) as session:
            rows.append(
                session.workflow(
                    study_case(case),
                    1,
                    "warm",
                    reference_scope=(scope["corpus_id"], scope["corpus_version"]),
                    question=(
                        "Summarize gingival disease history "
                        "with separately scoped reference context."
                    ),
                )
            )
    except Exception as error:
        reason = "remaining_reference_workflow_failed"
        if isinstance(error, HTTPStatusError):
            code = error.response.json().get("error", {}).get("code")
            if code in {
                "no_reference_concepts",
                "reference_unavailable",
                "reference_scope_denied",
                "http_error",
            }:
                reason = code
        rows.append(
            StudyObservation(
                experiment="G",
                arm="warm",
                case_id=case["case_id"],
                repeat=1,
                status="blocked",
                reason=reason,
                metrics={"latency_ms": (perf_counter() - started) * 1000},
                artifacts={"error_type": type(error).__name__},
            )
        )
    save(backend.directory / "result.json", [r.model_dump(mode="json") for r in rows])
    # A reference failure must not suppress independent patient-only reliability trials.
    measured = reliability(
        backend,
        0,
        scenarios=("healthy", "a2a_outage", "a2a_recovery"),
        question="Summarize gingival disease history and missing evidence.",
        as_of=AS_OF.isoformat(),
    )
    for item in measured:
        rows.append(
            StudyObservation(
                experiment="G",
                arm=item.case_id,
                case_id=case["case_id"],
                repeat=0,
                status=item.status,
                reason=item.reason,
                metrics={
                    "workflow_completion": item.metrics.get("workflow_completion_rate"),
                    "expected_failure_handled": item.metrics.get("expected_outcome_rate"),
                    "latency_ms": item.metrics.get(
                        "latency_ms", item.metrics.get("failure_latency_ms")
                    ),
                },
                counts=item.counts,
                execution_sha256=item.execution_sha256,
                trace_sha256=item.trace_sha256,
            )
        )
    save(backend.directory / "result.json", [r.model_dump(mode="json") for r in rows])
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve(strict=True)
    manifest = json.loads((output / "manifest.json").read_bytes())
    if manifest["code"] != source_hashes():
        raise ValueError("frozen_code_changed")
    with output_lock(output / ".evaluation.lock"):
        original = output / "tasks/small_protocol/001/result.json"
        prior = json.loads(original.read_bytes())
        if not any(r["experiment"] == "G" and r["status"] == "blocked" for r in prior) or any(
            r["experiment"] == "G" and r["arm"] != "setup" for r in prior
        ):
            raise ValueError("requires_recorded_first_reference_precondition_failure")
        attempt = output / "tasks/remaining_workflows/001"
        attempt.mkdir(parents=True, exist_ok=False)
        save(
            attempt / "invocation.json",
            {
                "script_sha256": file_checksum(Path(__file__)),
                "maximum_additional_workflows": 4,
                "source_manifest_sha256": file_checksum(output / "manifest.json"),
            },
        )
        backend = ExpandedBackend(output, StudySettings.model_validate(manifest["settings"]))
        case = next(c for c in manifest["cases"] if c["case_id"] == "small")
        backend.directory = attempt
        backend.select_patient(case)
        backend.references.allowed_corpora = frozenset(
            s["corpus_id"] + "@" + s["corpus_version"] for s in manifest["scopes"]
        )
        try:
            rows = remaining(backend, case)
            print(json.dumps({"observations": len(rows), "statuses": [r.status for r in rows]}))
        finally:
            backend.close()


if __name__ == "__main__":
    main()
