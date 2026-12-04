"""Versioned A-G study, connected to the existing research CLI and application services."""

import asyncio
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile

from httpx2 import Client
from mage_med_verification.sources import digest

from mage_med_evaluation.r8_audit import historical_audit, preservation_snapshot
from mage_med_evaluation.r8_backend import ROOT, StudyBackend, load_study
from mage_med_evaluation.r8_experiments import (
    PROMPT,
    PROMPT_VERSION,
    knowledge_experiment,
    matched_generated_verification,
    reference_verification_experiment,
    retrieval_experiment,
    temporal_experiment,
    verification_experiment,
)
from mage_med_evaluation.r8_exports import save_json, track, write_study
from mage_med_evaluation.r8_models import StudyObservation, StudySettings
from mage_med_evaluation.r8_protocols import (
    ProtocolSession,
    interoperability,
    security,
    security_protocol_regressions,
)


def environment_manifest() -> dict[str, Any]:
    result: dict[str, Any] = {
        "python": platform.python_version(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "libraries": {
            name: importlib.metadata.version(name)
            for name in (
                "mlflow-skinny",
                "torch",
                "sentence-transformers",
                "faiss-cpu",
                "mcp",
                "a2a-sdk",
                "pydantic",
                "fastapi",
                "numpy",
            )
        },
    }
    if platform.system() == "Windows":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("load", ctypes.c_ulong),
                ("total_physical", ctypes.c_ulonglong),
                ("available_physical", ctypes.c_ulonglong),
                ("total_page", ctypes.c_ulonglong),
                ("available_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("available_virtual", ctypes.c_ulonglong),
                ("reserved", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            result["physical_memory_bytes"] = status.total_physical
            result["available_memory_bytes"] = status.available_physical
    return result


async def run_study(directory: Path, settings: StudySettings) -> dict[str, Any]:
    manifest = load_study()
    directory = directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    metadata: dict[str, Any] = {
        "version": settings.version,
        "settings": settings.model_dump(mode="json"),
        "manifest_sha256": digest(manifest.model_dump(mode="json")),
        "environment": environment_manifest(),
        "git_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip(),
        "source_files": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for base in (
                ROOT / "services/evaluation",
                ROOT / "apps/backend/src",
                ROOT / "packages/contracts/src",
            )
            for p in base.rglob("*.py")
            if "__pycache__" not in p.parts
        },
        "clinical_factual_entailment": "not_measured_requires_independent_clinical_review",
        "heldout_policy": (
            "question_only_not_independent_patient; frozen_before_execution; "
            "no_prompt_or_settings_tuning"
        ),
        "p95_policy": (
            "nearest_rank_only_when_at_least_20_requests; "
            "dependent_request_descriptive_not_patient_population"
        ),
    }
    before = preservation_snapshot(ROOT, directory)
    with ZipFile(directory / "executed-source.zip", "x", ZIP_DEFLATED) as archive:
        for name in metadata["source_files"]:
            archive.writestr(name, (ROOT / name).read_bytes())
    save_json(directory / "historical-preservation-before.json", before)
    save_json(directory / "historical-audit.json", historical_audit(ROOT))
    save_json(directory / "dataset.json", manifest.model_dump(mode="json"))
    save_json(directory / "environment.json", metadata["environment"])
    rows: list[StudyObservation] = []
    backend = StudyBackend(directory, settings)
    setup_error = None
    try:
        started = perf_counter()
        try:
            backend.prepare()
            metadata["fixture_prepare_ms"] = (perf_counter() - started) * 1000
            resolved = []
            for case in manifest.cases:
                patient_ids, reference_ids, rationales = backend.labels(case)
                resolved.append(
                    {
                        **case.model_dump(mode="json"),
                        "patient_id": str(backend.patient),
                        "relevant_patient_ids": sorted(patient_ids),
                        "relevant_reference_chunk_ids": sorted(reference_ids),
                        "reference_annotation_rationales": rationales,
                    }
                )
            save_json(directory / "resolved-labels.json", resolved)
        except Exception as error:
            setup_error = "fixture_preparation_failed"
            metadata["setup_error_type"] = type(error).__name__
        if not setup_error and settings.run_live:
            metadata["channels"] = await asyncio.to_thread(backend.prepare_live)
            metadata["llm"] = (await backend.llm.availability()).model_dump(mode="json")
            metadata["generation_settings"] = backend.llm.options.model_dump(mode="json")
            metadata["reference_index_sha256"] = getattr(backend, "reference_index_sha256", None)
            metadata["all_source_vector_manifest_sha256"] = (
                digest(backend.all_source_vector_manifest)
                if hasattr(backend, "all_source_vector_manifest")
                else None
            )
        metadata["operational_prerequisites"] = {}
        with Client(trust_env=False, timeout=15) as http:
            for label, url in {
                "operator_api": "http://127.0.0.1:8000/api/v1/health/live",
                "operator_a2a": "http://127.0.0.1:9001/.well-known/agent-card.json",
                "ollama": "http://127.0.0.1:11434/api/version",
            }.items():
                try:
                    metadata["operational_prerequisites"][label] = http.get(url).status_code
                except Exception as error:
                    metadata["operational_prerequisites"][label] = type(error).__name__
        save_json(
            directory / "prerequisites.json",
            {
                k: v
                for k, v in metadata.items()
                if k
                in {
                    "channels",
                    "llm",
                    "generation_settings",
                    "operational_prerequisites",
                    "setup_error_type",
                }
            },
        )

        def checkpoint() -> None:
            keys = [(r.experiment, r.arm, r.case_id, r.repeat) for r in rows]
            if len(keys) != len(set(keys)):
                raise ValueError("duplicate_observation_identity")
            save_json(directory / "checkpoint.json", [r.model_dump(mode="json") for r in rows])

        for repeat in range(settings.repeats):
            for experiment in settings.experiments:
                print(
                    json.dumps({"experiment": experiment, "repeat": repeat, "stage": "started"}),
                    flush=True,
                )
                if setup_error:
                    rows.append(
                        StudyObservation(
                            experiment=experiment,
                            arm="setup",
                            case_id="unavailable_fixture",
                            repeat=repeat,
                            status="blocked",
                            reason=setup_error,
                        )
                    )
                    continue
                if experiment == "D":
                    rows.extend(verification_experiment(backend, repeat))
                elif experiment == "E":
                    rows.extend(await security(backend, repeat))
                if not settings.run_live:
                    rows.append(
                        StudyObservation(
                            experiment=experiment,
                            arm="live_gate",
                            case_id="explicitly_disabled",
                            repeat=repeat,
                            status="not_run",
                            reason="live_services_not_enabled",
                        )
                    )
                    checkpoint()
                    continue
                if experiment in {"A", "B", "C"}:
                    for case in manifest.cases:
                        if (experiment == "B" and not case.knowledge) or (
                            experiment == "C" and not case.temporal
                        ):
                            continue
                        print(
                            json.dumps(
                                {"experiment": experiment, "case": case.case_id, "stage": "running"}
                            ),
                            flush=True,
                        )
                        try:
                            if experiment == "A":
                                rows.extend(
                                    await asyncio.to_thread(
                                        retrieval_experiment, backend, case, repeat
                                    )
                                )
                            elif experiment == "B":
                                if metadata.get("llm", {}).get("status") != "available":
                                    for arm in (
                                        "patient_only",
                                        "patient_plus_reference_vector",
                                        "patient_plus_reference_graph",
                                    ):
                                        rows.append(
                                            StudyObservation(
                                                experiment="B",
                                                arm=arm,
                                                case_id=case.case_id,
                                                repeat=repeat,
                                                status="blocked",
                                                reason="local_llm_unavailable",
                                            )
                                        )
                                else:
                                    rows.extend(await knowledge_experiment(backend, case, repeat))
                            else:
                                rows.extend(
                                    await asyncio.to_thread(
                                        temporal_experiment, backend, case, repeat
                                    )
                                )
                        except Exception:
                            rows.append(
                                StudyObservation(
                                    experiment=experiment,
                                    arm="case_execution",
                                    case_id=case.case_id,
                                    repeat=repeat,
                                    status="failed",
                                    reason="case_execution_failed",
                                )
                            )
                        checkpoint()
                elif experiment == "D":
                    try:
                        rows.extend(
                            await asyncio.to_thread(
                                reference_verification_experiment,
                                backend,
                                next(c for c in manifest.cases if c.knowledge),
                                repeat,
                            )
                        )
                    except Exception:
                        rows.append(
                            StudyObservation(
                                experiment="D",
                                arm="reference_verifier",
                                case_id="reference_setup",
                                repeat=repeat,
                                status="blocked",
                                reason="reference_evidence_unavailable",
                            )
                        )
                checkpoint()
        if settings.run_live and not setup_error and set(settings.experiments) & {"F", "G"}:
            try:
                with ProtocolSession(backend) as session:
                    knowledge_case = next(c for c in manifest.cases if c.knowledge)
                    for repeat in range(settings.repeats):
                        if "F" in settings.experiments:
                            rows.extend(await interoperability(session, knowledge_case, repeat))
                        if "G" in settings.experiments:
                            for index in range(2):
                                temperature = "cold" if repeat == 0 and index == 0 else "warm"
                                try:
                                    row = await asyncio.to_thread(
                                        session.workflow,
                                        [c for c in manifest.cases if c.knowledge][index],
                                        repeat * 2 + index,
                                        temperature,
                                        review=index == 1,
                                    )
                                    rows.append(row)
                                except Exception:
                                    rows.append(
                                        StudyObservation(
                                            experiment="G",
                                            arm=temperature,
                                            case_id=knowledge_case.case_id,
                                            repeat=repeat * 2 + index,
                                            status="failed",
                                            reason="integrated_workflow_or_tracking_failed",
                                        )
                                    )
                                checkpoint()
            except Exception as error:
                metadata["protocol_startup_error_type"] = type(error).__name__
                for experiment in ("F", "G"):
                    if experiment in settings.experiments and not any(
                        r.experiment == experiment for r in rows
                    ):
                        rows.append(
                            StudyObservation(
                                experiment=experiment,
                                arm="protocol_setup",
                                case_id="required_services",
                                repeat=0,
                                status="blocked",
                                reason="owned_protocol_workers_unavailable",
                            )
                        )
        if settings.run_live and "E" in settings.experiments and not setup_error:
            rows.extend(await asyncio.to_thread(security_protocol_regressions, directory))
        if settings.run_live and "D" in settings.experiments and not setup_error:
            rows.extend(await asyncio.to_thread(matched_generated_verification, backend))
        checkpoint()
    finally:
        backend.close()
    missing = [
        name
        for name, expected in before.items()
        if not (ROOT / name).is_file()
        or hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected
    ]
    metadata["historical_preservation"] = {
        "files_checked": len(before),
        "changed_or_missing": missing,
    }
    recipe = {
        "version": settings.version,
        "metric_version": settings.metric_version,
        "settings_sha256": digest(settings.model_dump(mode="json")),
        "manifest_sha256": metadata["manifest_sha256"],
        "code_sha256": digest(metadata["source_files"]),
        "lock_sha256": hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest(),
        "model_digest": metadata.get("llm", {}).get("model_info", {}).get("digest")
        if metadata.get("llm", {}).get("model_info")
        else None,
        "prompt_sha256": digest(PROMPT),
        "prompt_version": PROMPT_VERSION,
        "embedding_revision": backend.embedding.provider.spec.revision,
        "graph_schema_versions": (
            "0001_multi_tier_graph,0002_patient_projection,0003_reference_projection"
        ),
    }
    metadata["tracking_recipe"] = recipe
    metadata["tracking"] = []
    for row in rows:
        metadata["tracking"].append(track(directory, row, recipe))
    write_study(directory, rows, metadata)
    status = (
        "failed"
        if missing or any(r.status == "failed" for r in rows)
        else "blocked"
        if any(r.status in {"blocked", "not_run"} for r in rows)
        or any(r["status"] != "recorded" for r in metadata["tracking"])
        else "run"
    )
    result = {
        "status": status,
        "counts": dict(Counter(r.status for r in rows)),
        "tracking_recorded": sum(t["status"] == "recorded" for t in metadata["tracking"]),
        "observations": len(rows),
        "output": str(directory),
        "historical_files_unchanged": not missing,
    }
    save_json(directory / "result.json", result)
    return result
