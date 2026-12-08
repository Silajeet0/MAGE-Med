"""Reproducible, resumable local Synthea import using established application services."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.dataset_inventory import (
    PatientFile,
    acquisition_report,
    file_hash,
    representative_patients,
    scan_dataset,
)
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import FhirImportService
from mage_med_backend.persistence import ClinicalNoteChunkRecord, ClinicalNoteRecord
from mage_med_contracts import ResourceImportStatus
from mage_med_contracts.embeddings import EmbeddingScope, EmbeddingSearchRequest
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver
from sqlalchemy import func, select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _output_path(path: Path, sources: list[Path]) -> Path:
    resolved = path.resolve()
    protected = [ROOT / "data/raw", ROOT / ".git", *sources]
    if any(
        resolved.is_relative_to(p.resolve()) or p.resolve().is_relative_to(resolved)
        for p in protected
    ):
        raise ValueError("output_must_be_separate_from_raw_sources_and_repository_root")
    return resolved


def run(args: argparse.Namespace) -> dict[str, Any]:
    started = time.perf_counter()
    dataset = args.dataset_dir.resolve(strict=True)
    references = args.reference_dir.resolve()
    output = _output_path(args.output_dir, [dataset, references])
    manifests = _output_path(args.manifest_dir, [dataset, references])
    if args.patient_limit < 1:
        raise ValueError("patient_limit_must_be_positive")
    if not 1 <= args.max_file_mib <= 100:
        raise ValueError("max_file_mib_must_be_between_1_and_100")
    if not args.dry_run:
        binding = output / "dataset.json"
        identity = {
            "dataset_id": args.dataset_id,
            "dataset_version": args.dataset_version,
            "source_root": str(dataset),
            "synthetic": True,
        }
        if binding.exists():
            if json.loads(binding.read_bytes()) != identity:
                raise ValueError("output_is_bound_to_a_different_dataset")
        elif (output / "cohort.sqlite").exists():
            raise ValueError("refusing_unbound_existing_database")
        else:
            write_json(binding, identity)
    print(json.dumps({"stage": "inventory", "status": "running"}), flush=True)
    inventory = scan_dataset(dataset)
    selected = representative_patients(
        inventory.patients, None if args.all_patients else args.patient_limit
    )
    reference_files = (
        [
            {
                "path": p.relative_to(references).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": file_hash(p),
            }
            for p in sorted(references.rglob("*"))
            if p.is_file()
        ]
        if references.is_dir()
        else []
    )
    seed = args.synthetic_seed
    metadata: list[dict[str, Any]] = []
    for path in sorted((dataset / "metadata").glob("*.json")):
        value = json.loads(path.read_bytes())
        metadata.append(value)
        if seed is None and isinstance(value.get("seed"), int):
            seed = value["seed"]
    if seed is None:
        raise ValueError("synthetic_seed_required_from_metadata_or_flag")
    # This command is explicitly Synthea-only. Original source bytes remain untouched.
    settings = Settings()
    run_id = str(uuid4())
    run_output = output / "runs" / run_id
    run_output.mkdir(parents=True, exist_ok=False)
    manifest_path = manifests / f"{run_id}.json"
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "run_id": run_id,
        "started_at": datetime.now(UTC).isoformat(),
        "status": "running",
        "dry_run": args.dry_run,
        "synthetic": True,
        "synthetic_seed": seed,
        "synthetic_declaration": "user_supplied_synthea_dataset; original_bytes_unchanged",
        "dataset_id": args.dataset_id,
        "dataset_version": args.dataset_version,
        "generator_metadata": metadata,
        "source_root": str(dataset),
        "selected_patients": len(selected),
        "cohort_patients": len(inventory.patients),
        "selection": "greedy_resource_gender_birth_decade_bundle_size_coverage_v1",
        "files": inventory.files,
        "reference_files": reference_files,
        "inventory_errors": inventory.errors,
        "csv_validation": inventory.csv_validation,
        "standalone_notes": (
            "not_imported; FHIR DocumentReference authoritative; explicit identity required"
        ),
        "generator_git_commit": None,
        "dataset_license": "not_supplied_with_export; upstream_Synthea_Apache-2.0_not_attested",
        "export_configuration": (
            "only supplied metadata is known; complete configuration unavailable"
        ),
        "reference_ingestion": "not_run; raw XML requires curated versioned licensed package",
        "clinical_review": "no_generation_or_review_action_performed",
        "results": [],
        "output_dir": str(run_output),
        "manifest": str(manifest_path),
    }
    population = inventory.population()
    write_json(run_output / "population.json", population)
    (run_output / "reference_acquisition.md").write_text(
        acquisition_report(population, reference_files), encoding="utf-8"
    )
    write_json(manifest_path, report)
    try:
        if args.dry_run:
            with tempfile.TemporaryDirectory(prefix="validation-", dir=run_output) as temporary:
                _import_selected(
                    args,
                    settings,
                    selected,
                    Path(temporary) / "validation.sqlite",
                    seed,
                    report,
                    manifest_path,
                )
        else:
            _import_selected(
                args, settings, selected, output / "cohort.sqlite", seed, report, manifest_path
            )
    except (Exception, KeyboardInterrupt) as exc:
        report["batch_error_type"] = type(exc).__name__
    changed = [
        r["path"]
        for r in inventory.files
        if not (dataset / r["path"]).is_file() or file_hash(dataset / r["path"]) != r["sha256"]
    ]
    reference_changed = [
        r["path"]
        for r in reference_files
        if not (references / r["path"]).is_file()
        or file_hash(references / r["path"]) != r["sha256"]
    ]
    report["source_integrity"] = {
        "status": "passed" if not changed and not reference_changed else "failed",
        "changed_files": changed,
        "changed_reference_files": reference_changed,
    }
    failures = sum(r["status"] != "validated" for r in report["results"])
    report["statistics"] = {
        "validated_files": sum(r["status"] == "validated" for r in report["results"]),
        "failed_files": sum(r["status"] == "failed" for r in report["results"]),
        "degraded_files": sum(r["status"] == "degraded" for r in report["results"]),
        "unattempted_files": len(selected) - len(report["results"]),
        "replayed_files": sum(bool(r.get("reused")) for r in report["results"]),
    }
    report["status"] = (
        "failed"
        if failures
        or len(report["results"]) != len(selected)
        or report.get("batch_error_type")
        or changed
        or reference_changed
        or inventory.errors
        or inventory.csv_validation["status"] == "mismatch"
        or inventory.quality["duplicate_resource_aliases"]
        or inventory.quality["references"].get("cross_patient_link", 0)
        or inventory.quality["references"].get("patient_link_unresolved", 0)
        or inventory.quality["references"].get("encounter_link_unresolved_or_cross_patient", 0)
        or inventory.quality["attachments"].get("invalid_embedded_text", 0)
        else "passed"
    )
    report["completed_at"] = datetime.now(UTC).isoformat()
    report["elapsed_seconds"] = time.perf_counter() - started
    write_json(manifest_path, report)
    write_json(run_output / "report.json", report)
    print(
        json.dumps(
            {
                "status": report["status"],
                "manifest": str(manifest_path),
                "output": str(run_output),
                "statistics": report["statistics"],
            }
        ),
        flush=True,
    )
    return report


def _import_selected(
    args: argparse.Namespace,
    settings: Settings,
    selected: list[PatientFile],
    database: Path,
    seed: int,
    report: dict[str, Any],
    manifest: Path,
) -> None:
    config = Config(str(ROOT / "apps/backend/alembic.ini"))
    database_url = f"sqlite:///{database.as_posix()}"
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(database_url)
    service = FhirImportService(
        engine,
        max_bytes=args.max_file_mib * 1024 * 1024,
        text_import_root=args.dataset_dir.resolve(),
        max_note_bytes=settings.clinical_text_max_note_bytes,
        chunk_characters=settings.clinical_text_chunk_characters,
        chunk_overlap=settings.clinical_text_chunk_overlap,
    )
    driver = None
    embeddings = None
    try:
        if not args.dry_run and not args.skip_graph:
            driver = create_neo4j_driver(
                uri=args.graph_uri or settings.neo4j_uri,
                username=settings.neo4j_username,
                password=settings.neo4j_password,
                timeout_seconds=settings.neo4j_timeout_seconds,
            )
        if not args.dry_run and not args.skip_index:
            embeddings = EmbeddingService(
                engine,
                create_embedding_provider(settings),
                database.parent / "indexes",
                max_sources=settings.embedding_max_sources,
            )
        for position, item in enumerate(selected, 1):
            result: dict[str, Any] = {
                "file": item.path.relative_to(args.dataset_dir.resolve()).as_posix(),
                "sha256": item.sha256,
                "status": "failed",
            }
            try:
                if item.path.stat().st_size > args.max_file_mib * 1024 * 1024:
                    raise ValueError("file_exceeds_configured_size")
                content = item.path.read_bytes()

                if hashlib.sha256(content).hexdigest() != item.sha256:
                    raise ValueError("source_changed_since_inventory")
                import_started = time.perf_counter()
                imported = service.import_bytes(
                    content,
                    original_filename=item.path.name,
                    source_locator=str(item.path.resolve()),
                    dataset_id=args.dataset_id,
                    dataset_version=args.dataset_version,
                    synthetic_seed=seed,
                    synthetic_dataset=True,
                    actor_id="synthea-batch-cli",
                )
                result.update(
                    import_seconds=time.perf_counter() - import_started,
                    import_id=str(imported.import_id),
                    reused=imported.idempotent_replay,
                    record_counts=imported.record_counts,
                    outcomes=dict(
                        Counter(f"{r.resource_type}:{r.status.value}" for r in imported.resources)
                    ),
                    errors=[
                        {
                            "resource_type": r.resource_type,
                            "resource_id": r.resource_id,
                            "status": r.status.value,
                            "issues": r.issues,
                        }
                        for r in imported.resources
                        if r.status
                        in {ResourceImportStatus.UNUSABLE, ResourceImportStatus.UNAVAILABLE}
                    ],
                )
                patients = [
                    r.normalized_id
                    for r in imported.resources
                    if r.resource_type == "Patient" and r.normalized_id
                ]
                if len(patients) != 1 or result["errors"] or imported.status.value != "succeeded":
                    result["error_code"] = "resource_validation_failed"
                else:
                    patient_id = patients[0]
                    result["patient_id"] = str(patient_id)
                    result["graph"] = {"status": "not_run"}
                    result["index"] = {"status": "not_run"}
                    if driver is not None:
                        try:
                            graph_started = time.perf_counter()
                            synced = GraphSyncService(
                                engine,
                                Neo4jGraphRepository(driver, database=settings.neo4j_database),
                            ).synchronize(patient_id=patient_id)
                            result["graph"] = {
                                "status": "passed",
                                "nodes": synced.node_count,
                                "relationships": synced.relationship_count,
                                "skipped_allergies": synced.skipped_allergy_count,
                                "seconds": time.perf_counter() - graph_started,
                            }
                        except Exception as exc:
                            result["graph"] = {
                                "status": "unavailable",
                                "error_type": type(exc).__name__,
                                "error_code": getattr(exc, "code", None),
                                "seconds": time.perf_counter() - graph_started,
                            }
                    with Session(engine) as session:
                        chunks = (
                            session.scalar(
                                select(func.count())
                                .select_from(ClinicalNoteChunkRecord)
                                .join(ClinicalNoteRecord)
                                .where(ClinicalNoteRecord.patient_id == str(patient_id))
                            )
                            or 0
                        )
                    result["note_chunks"] = chunks
                    if embeddings is not None:
                        if not chunks:
                            result["index"] = {
                                "status": "not_applicable",
                                "reason": "no_note_chunks",
                            }
                        else:
                            try:
                                scope = EmbeddingScope(
                                    kind="patient", patient_id=UUID(str(patient_id))
                                )
                                index_started = time.perf_counter()
                                indexed = embeddings.build(scope)
                                index_seconds = time.perf_counter() - index_started
                                reloaded = embeddings.get_index(scope, indexed.manifest.index_id)
                                search_started = time.perf_counter()
                                search = embeddings.search(
                                    scope,
                                    EmbeddingSearchRequest(
                                        index_id=reloaded.index_id,
                                        query="clinical history",
                                        top_k=3,
                                    ),
                                )
                                retrieval_seconds = time.perf_counter() - search_started
                                if (
                                    not search.matches
                                    or len({s.source_id for s in reloaded.sources})
                                    != reloaded.vector_count
                                ):
                                    raise ValueError("index_source_mapping_verification_failed")
                                result["index"] = {
                                    "status": "passed",
                                    "index_id": str(indexed.manifest.index_id),
                                    "vectors": indexed.manifest.vector_count,
                                    "reused": indexed.reused,
                                    "model_revision": indexed.manifest.model.revision,
                                    "faiss_sha256": indexed.manifest.faiss_sha256,
                                    "seconds": index_seconds,
                                    "inference_ms": indexed.manifest.inference_ms,
                                    "reload": "passed",
                                    "retrieval_seconds": retrieval_seconds,
                                    "retrieved_sources": [
                                        str(m.source.source_id) for m in search.matches
                                    ],
                                    "faiss_bytes": sum(
                                        p.stat().st_size
                                        for p in (
                                            database.parent
                                            / "indexes/patient"
                                            / str(patient_id)
                                            / str(indexed.manifest.index_id)
                                        ).glob("*.faiss")
                                    ),
                                }
                            except Exception as exc:
                                result["index"] = {
                                    "status": "unavailable",
                                    "error_type": type(exc).__name__,
                                    "seconds": time.perf_counter() - index_started,
                                }
                    result["status"] = (
                        "validated"
                        if args.dry_run
                        or (
                            result["graph"]["status"] == "passed"
                            and result["index"]["status"] in {"passed", "not_applicable"}
                        )
                        else "degraded"
                    )
            except Exception as exc:
                # Exception strings may include clinical text, paths or credentials.
                result["error_type"] = type(exc).__name__
            report["results"].append(result)
            write_json(manifest, report)
            print(
                json.dumps(
                    {
                        "stage": "patient",
                        "completed": position,
                        "total": len(selected),
                        "status": result["status"],
                        "reused": result.get("reused", False),
                    }
                ),
                flush=True,
            )
    finally:
        if driver is not None:
            driver.close()
        engine.dispose()


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument("--dataset-dir", type=Path, default=ROOT / "data/raw/synthea")
    value.add_argument("--reference-dir", type=Path, default=ROOT / "data/raw/reference")
    value.add_argument("--output-dir", type=Path, default=ROOT / "data/processed/synthea")
    value.add_argument("--manifest-dir", type=Path, default=ROOT / "data/manifests/local/synthea")
    value.add_argument("--dataset-id", default="supplied-synthea-20261208")
    value.add_argument("--dataset-version", default="1")
    value.add_argument("--synthetic-seed", type=int)
    value.add_argument("--patient-limit", type=int, default=10)
    value.add_argument("--all-patients", action="store_true")
    value.add_argument("--dry-run", action="store_true")
    value.add_argument("--skip-graph", action="store_true")
    value.add_argument("--skip-index", action="store_true")
    value.add_argument("--graph-uri")
    value.add_argument("--max-file-mib", type=int, default=100)
    return value


def main() -> None:
    try:
        report = run(parser().parse_args())
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "failed", "error_type": type(exc).__name__}), flush=True)
        raise SystemExit(1) from None
    raise SystemExit(0 if report["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
