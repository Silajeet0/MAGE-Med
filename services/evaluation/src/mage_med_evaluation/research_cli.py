"""Reusable, bounded research runner. Disabled live gates are explicitly not run."""

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import os
import platform
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from mage_med_backend.harness.service import CLINICAL_INTELLIGENCE_VERSION
from mage_med_verification.sources import digest

from mage_med_evaluation.ablations import verification_ablation
from mage_med_evaluation.backend import PROMPT_VERSION, SYSTEM, ResearchBackend
from mage_med_evaluation.fixtures import load_benchmark
from mage_med_evaluation.metrics import summarize
from mage_med_evaluation.policy import policy_ablation
from mage_med_evaluation.reliability import reliability
from mage_med_evaluation.reporting import write_report
from mage_med_evaluation.research_models import Observation, Settings, TrackingRecipe
from mage_med_evaluation.tracking import record

ROOT = Path(__file__).resolve().parents[4]


def safe_failure_code(exc: Exception) -> str:
    """Persist fixed provider codes, never arbitrary exception text or bodies."""
    from mage_med_generation.provider import LLMError

    allowed = {
        "generation_timeout",
        "generation_truncated",
        "output_schema_invalid",
        "provider_unavailable",
        "context_limit_exceeded",
        "model_not_available",
        "model_changed_during_generation",
        "model_digest_mismatch",
        "generation_identity_or_completion_invalid",
        "generation_metrics_invalid",
        "provider_request_rejected",
        "provider_response_invalid",
    }
    if isinstance(exc, LLMError):
        return exc.code if exc.code in allowed else "generation_failed"
    return "retrieval_or_scoring_failed"


async def run(
    directory: Path, settings: Settings, *, root: Path = ROOT, tracking_db: Path | None = None
) -> dict[str, Any]:
    manifest, cases = load_benchmark(root / "data/synthetic/research_evaluation/v1", root)
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    tracking = []
    runtime: dict[str, Any] = {
        "python": platform.python_version(),
        "platform": platform.system(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "libraries": {
            name: importlib.metadata.version(name)
            for name in (
                "mlflow-skinny",
                "matplotlib",
                "sentence-transformers",
                "faiss-cpu",
                "torch",
                "a2a-sdk",
                "mcp",
                "pydantic",
            )
        },
        "manifest_sha256": digest(manifest.model_dump(mode="json")),
        "settings": settings.model_dump(mode="json"),
        "scope": "synthetic_patient_software_research",
        "clinical_factual_entailment": "requires_human_review",
    }
    backend = ResearchBackend(directory, settings)
    preparation_error = None
    try:
        try:
            backend.prepare()
        except Exception:
            preparation_error = "isolated_fixture_setup_failed"
        channels = {"vector": "not_run", "graph": "not_run"}
        if (
            settings.run_live
            and preparation_error is None
            and set(settings.experiments) & {1, 2, 6}
        ):
            channels = await asyncio.to_thread(backend.prepare_retrieval)
        runtime["retrieval_channels"] = channels
        if backend.prepared:
            runtime["canonical_source_fingerprint"] = backend.fingerprint
            runtime["embedding_spec"] = backend.embedding.provider.spec.model_dump(mode="json")
            runtime["index_sha256"] = getattr(backend, "index_sha256", None)
            runtime["graph_sha256"] = getattr(backend, "graph_sha256", None)
        runtime["generation_options"] = backend.llm.options.model_dump(mode="json")
        llm_status = await backend.llm.availability() if settings.run_live else None
        runtime["model"] = (
            llm_status.model_info.model_dump(mode="json")
            if llm_status and llm_status.model_info
            else None
        )
        for repeat in range(settings.repeats):
            for experiment in settings.experiments:
                if experiment == 5:
                    rows.append(
                        Observation(
                            experiment=5,
                            arm="chest_xray",
                            case_id="unavailable_model_and_dataset",
                            repeat=repeat,
                            status="blocked",
                            reason="compatible_labeled_dataset_and_pretrained_model_unavailable",
                        )
                    )
                    continue
                if experiment in {1, 2, 6} and not settings.run_live:
                    rows.append(
                        Observation(
                            experiment=experiment,
                            arm="live_gate",
                            case_id="explicitly_disabled",
                            repeat=repeat,
                            status="not_run",
                            reason="live_services_not_enabled",
                        )
                    )
                    continue
                if preparation_error is not None and experiment != 3:
                    rows.append(
                        Observation(
                            experiment=experiment,
                            arm="setup",
                            case_id="unavailable_fixture",
                            repeat=repeat,
                            status="blocked",
                            reason=preparation_error,
                        )
                    )
                    continue
                if experiment == 3:
                    rows.extend(
                        verification_ablation(
                            root / "data/synthetic/evidence_verification/v1", repeat
                        )
                    )
                    continue
                if experiment == 4:
                    rows.extend(await policy_ablation(backend, repeat))
                    continue
                if experiment == 6:
                    if (
                        channels != {"vector": "available", "graph": "available"}
                        or llm_status is None
                        or llm_status.status != "available"
                    ):
                        rows.append(
                            Observation(
                                experiment=6,
                                arm="full_workflow",
                                case_id="services_unavailable",
                                repeat=repeat,
                                status="blocked",
                                reason="required_workflow_service_unavailable",
                            )
                        )
                        continue
                    try:
                        rows.extend(await asyncio.to_thread(reliability, backend, repeat))
                    except Exception:
                        rows.append(
                            Observation(
                                experiment=6,
                                arm="full_workflow",
                                case_id="execution_error",
                                repeat=repeat,
                                status="failed",
                                reason="reliability_execution_failed",
                            )
                        )
                    continue
                jobs = [
                    (case, arm)
                    for case in cases
                    for arm in (
                        ("llm_only", "vector_rag", "hybrid_graphrag")
                        if experiment == 1
                        else ("temporal_graph", "non_temporal_graph")
                    )
                ]
                # Fixed seeded rotation reduces, but does not eliminate, cache/order effects.
                offset = (settings.seed + repeat) % len(jobs)
                jobs = jobs[offset:] + jobs[:offset]
                for case, arm in jobs:
                    needed = (
                        []
                        if arm == "llm_only"
                        else ["vector"]
                        if arm == "vector_rag"
                        else ["graph", "vector"]
                        if arm == "hybrid_graphrag"
                        else ["graph"]
                    )
                    if any(channels[c] != "available" for c in needed) or (
                        experiment == 1 and (llm_status is None or llm_status.status != "available")
                    ):
                        rows.append(
                            Observation(
                                experiment=experiment,
                                arm=arm,
                                case_id=case.case_id,
                                repeat=repeat,
                                status="blocked",
                                reason="required_model_or_retrieval_service_unavailable",
                            )
                        )
                        continue
                    started = perf_counter()
                    try:
                        observation = (
                            await backend.generation(case, arm, repeat)
                            if experiment == 1
                            else await asyncio.to_thread(
                                backend.temporal, case, arm == "temporal_graph", repeat
                            )
                        )
                        rows.append(observation)
                    except Exception as exc:
                        # Never log provider bodies, prompts, query strings or raw exception text.
                        rows.append(
                            Observation(
                                experiment=experiment,
                                arm=arm,
                                case_id=case.case_id,
                                repeat=repeat,
                                status="failed",
                                reason=safe_failure_code(exc),
                                metrics={"failure_latency_ms": (perf_counter() - started) * 1000},
                            )
                        )
                    (directory / "checkpoint.json").write_text(
                        json.dumps([r.model_dump(mode="json") for r in rows], indent=2),
                        encoding="utf-8",
                    )
    finally:
        backend.close()
    summaries = summarize(rows, seed=settings.seed, samples=settings.bootstrap_samples)
    source_files = {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for base in (
            root / "services",
            root / "apps/backend/src",
            root / "packages/contracts/src",
            root / "scripts",
        )
        for p in base.rglob("*.py")
        if "__pycache__" not in p.parts
    }
    runtime["source_files"] = source_files
    runtime["uv_lock_sha256"] = hashlib.sha256((root / "uv.lock").read_bytes()).hexdigest()
    recipe = TrackingRecipe(
        suite_sha256=digest(manifest.model_dump(mode="json")),
        code_sha256=digest(source_files),
        lock_sha256=runtime["uv_lock_sha256"],
        settings=settings,
        generation_options=backend.llm.options,
        model_id=runtime["model"]["model"] if runtime["model"] else None,
        model_digest=runtime["model"]["digest"] if runtime["model"] else None,
        embedding_revision=backend.embedding.provider.spec.revision,
        embedding_dimensions=backend.embedding.provider.spec.dimensions,
        index_sha256=getattr(backend, "index_sha256", None),
        graph_sha256=getattr(backend, "graph_sha256", None),
        prompt_version=PROMPT_VERSION,
        prompt_sha256=digest(SYSTEM),
        workflow_version=f"clinical_intelligence-{CLINICAL_INTELLIGENCE_VERSION}",
    )
    for row in rows:
        tracking.append(
            record(
                tracking_db or root / "var/evaluation/mlflow.sqlite",
                root / "var/evaluation/mlflow-artifacts",
                row,
                suite_sha256=digest(manifest.model_dump(mode="json")),
                settings_sha256=digest(settings.model_dump(mode="json")),
                metadata_sha256=digest(runtime),
                recipe=recipe,
            )
        )
    runtime["tracking"] = tracking
    write_report(directory, rows, summaries, runtime)
    return {
        "status": "failed"
        if any(r.status == "failed" for r in rows)
        else "degraded"
        if any(r.status in {"blocked", "not_run"} for r in rows)
        or any(t["status"] != "recorded" for t in tracking)
        else "run",
        "observations": len(rows),
        "measured": sum(r.status == "run" for r in rows),
        "tracking_recorded": sum(t["status"] == "recorded" for t in tracking),
        "output": str(directory),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("historical", "r8"), default="historical")
    parser.add_argument("--r8-experiments", nargs="+", choices=list("ABCDEFG"))
    parser.add_argument("--r8-correct-graph", type=Path, metavar="SOURCE_STUDY")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--experiments", nargs="+", type=int, choices=range(1, 7))
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--tracking-db", type=Path)
    args = parser.parse_args()
    if args.r8_correct_graph:
        from mage_med_evaluation.r8_correction import correct_study

        if (
            args.suite != "r8"
            or not args.output
            or any(
                (args.live, args.r8_experiments, args.experiments, args.tracking_db, args.repeats)
            )
        ):
            parser.error("correction needs --suite r8 and fresh --output; no execution options")
        result = correct_study(args.r8_correct_graph, args.output)
        print(json.dumps(result))
        raise SystemExit(0 if result["status"] == "run" else 1)
    if args.suite == "r8":
        from mage_med_evaluation.r8_models import StudySettings
        from mage_med_evaluation.r8_runner import run_study

        if args.experiments or args.tracking_db:
            parser.error("R8 uses A-G and a new tracking database inside its output directory")
        study = StudySettings(
            run_live=args.live,
            experiments=args.r8_experiments or list("ABCDEFG"),
            repeats=args.repeats if args.repeats is not None else 1,
        )
        output = args.output or ROOT / "var/evaluation/r8" / str(uuid4())
        result = asyncio.run(run_study(output, study))
        print(json.dumps(result))
        raise SystemExit(0 if result["status"] == "run" else 1)
    manifest, _ = load_benchmark(ROOT / "data/synthetic/research_evaluation/v1", ROOT)
    settings = manifest.fixed_settings.model_copy(
        update={
            "run_live": args.live,
            "experiments": args.experiments or manifest.fixed_settings.experiments,
            "repeats": args.repeats
            if args.repeats is not None
            else manifest.fixed_settings.repeats,
        }
    )
    settings = Settings.model_validate(settings.model_dump())
    output = args.output or ROOT / "var/evaluation/research" / str(uuid4())
    result = asyncio.run(run(output, settings, tracking_db=args.tracking_db))
    print(json.dumps(result))
    raise SystemExit(1 if result["status"] == "failed" else 0)


if __name__ == "__main__":
    main()
