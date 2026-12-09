"""Restartable local dataset administration through the established services."""

from __future__ import annotations

import json
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_ingestion.reference_corpus import canonical, checksum
from mage_med_ingestion.source_adapters import (
    ReferenceKind,
    XmlRecord,
    file_checksum,
    immutable_write,
    prepare_synthea,
    publish_packages,
    read_xml,
    revision_bundle,
)
from mage_med_knowledge_graph import create_neo4j_driver
from mage_med_knowledge_graph.reference import ReferenceGraphRepository
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import FhirImportService
from mage_med_backend.persistence.models import (
    ClinicalNoteChunkRecord,
    ClinicalNoteRecord,
    ImportManifestRecord,
    PatientRecord,
    ReferenceCorpusRecord,
)
from mage_med_backend.reference.graph import ReferenceGraphService
from mage_med_backend.reference.service import ReferenceCorpusService

ROOT = Path(__file__).resolve().parents[4]


@dataclass(frozen=True)
class DatasetOptions:
    source_root: Path
    output: Path
    graph_uri: str
    patient_limit: int | None = None
    reference_limit: int | None = None
    synthetic_seed: int | None = None


def save(path: Path, value: Any) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(canonical(value))
    temporary.replace(path)


@contextmanager
def output_lock(path: Path) -> Iterator[None]:
    """OS-owned lock releases even after process death; no stale lock deletion."""
    with path.open("a+b") as stream:
        stream.seek(0)
        stream.write(b"0")
        stream.flush()
        stream.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if sys.platform == "win32":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def discover(root: Path, pattern: str) -> list[Path]:
    paths = sorted(root.rglob(pattern))
    if any(p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) for p in paths):
        raise ValueError("source_symlink_escape_or_alias")
    return [p for p in paths if p.is_file()]


def run_datasets(options: DatasetOptions, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or Settings()
    source = options.source_root.resolve(strict=True)
    output = options.output.resolve()
    protected = [
        source,
        ROOT / "data/raw",
        ROOT / "data/synthetic",
        ROOT / "data/reference",
        ROOT / "docs",
        ROOT / ".git",
        ROOT / "var",
    ]
    if any(output.is_relative_to(p) or p.is_relative_to(output) for p in protected):
        raise ValueError("output_overlaps_protected_data")
    for limit in (options.patient_limit, options.reference_limit):
        if limit is not None and limit < 1:
            raise ValueError("limits_must_be_positive")
    # Never adopt an old operator/cohort store. The new binding survives retries.
    binding = output / "dataset.json"
    if output.exists() and not binding.exists() and any(output.iterdir()):
        raise ValueError("refusing_unbound_nonempty_output")
    output.mkdir(parents=True, exist_ok=True)
    with output_lock(output / ".ingestion.lock"):
        identity = {
            "schema_version": "1.0.0",
            "source_root": str(source),
            "output": str(output),
            "graph_uri": options.graph_uri,
            "graph_database": settings.neo4j_database,
            "synthetic": True,
        }
        if binding.exists():
            if json.loads(binding.read_bytes()) != identity:
                raise ValueError("output_binding_mismatch")
        else:
            save(binding, identity)
        return _run(options, settings, source, output)


def _run(options: DatasetOptions, settings: Settings, source: Path, output: Path) -> dict[str, Any]:
    run_id = str(uuid4())
    receipts = output / "runs"
    receipts.mkdir(exist_ok=True)
    receipt = receipts / (run_id + ".json")
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "run_id": run_id,
        "status": "running",
        "started_at": datetime.now(UTC).isoformat(),
        "sources": [],
        "results": [],
        "patient_data": "synthetic_synthea",
        "reference_data": "public_nlm_not_patient_data",
        "generation": "not_run",
        "review": "no_review_action",
        "receipt": str(receipt),
        "selection": {
            "patient_limit": options.patient_limit,
            "reference_limit_per_kind": options.reference_limit,
        },
    }
    save(receipt, report)
    ledger_path = output / "source-checksums.json"
    previous = json.loads(ledger_path.read_bytes()) if ledger_path.exists() else {}
    current: dict[str, str] = {}
    source_state_path = output / "source-revisions.json"
    source_state = json.loads(source_state_path.read_bytes()) if source_state_path.exists() else {}
    engine = None
    driver = None

    def outcome(
        stage: str, identity: str, operation: Callable[[], dict[str, Any]]
    ) -> dict[str, Any] | None:
        try:
            result = operation()
            report["results"].append(
                {
                    "stage": stage,
                    "source": identity,
                    "status": "failed" if result.get("validation_failed") else "passed",
                    "result": result,
                }
            )
            return result
        except Exception as exc:
            report["results"].append(
                {
                    "stage": stage,
                    "source": identity,
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "error_code": str(exc)
                    if str(exc)
                    in {
                        "source_changed_during_import",
                        "conflicting_source_identity",
                        "invalid_supported_fhir_resource",
                        "unsafe_or_missing_corpus_file",
                        "xml_entities_or_non_utf8_encoding_forbidden",
                        "invalid_source_xml",
                    }
                    else "processing_failed",
                }
            )
            return None
        finally:
            save(receipt, report)
            print(
                json.dumps(
                    {
                        "stage": stage,
                        "completed_steps": len(report["results"]),
                        "status": report["results"][-1]["status"]
                        if report["results"]
                        else "interrupted",
                    }
                ),
                flush=True,
            )

    def inventory(path: Path) -> str:
        if not path.resolve().is_relative_to(source):
            raise ValueError("source_symlink_escape_or_alias")
        name = path.relative_to(source).as_posix()
        digest = file_checksum(path)
        current[name] = digest
        report["sources"].append(
            {
                "path": name,
                "sha256": digest,
                "bytes": path.stat().st_size,
                "change": "unchanged"
                if previous.get(name) == digest
                else "changed"
                if name in previous
                else "new",
            }
        )
        return name

    try:
        fhir_files = discover(source / "synthea/fhir", "*.json")
        xml_files = {
            kind: discover(source / "reference" / kind, "*.xml") for kind in ("medlineplus", "mesh")
        }
        if not fhir_files or any(not files for files in xml_files.values()):
            raise ValueError("all_three_source_directories_require_supported_files")
        for path in [*fhir_files, *(p for files in xml_files.values() for p in files)]:
            inventory(path)
        save(receipt, report)
        seed = options.synthetic_seed
        metadata = discover(source / "synthea/metadata", "*.json")
        seeds = set()
        for path in metadata:
            inventory(path)
            value = json.loads(path.read_bytes()).get("seed")
            if type(value) is int:
                seeds.add(value)
        if seed is None and len(seeds) == 1:
            seed = seeds.pop()
        if seed is None:
            raise ValueError("unambiguous_synthea_seed_required")
        report["synthetic_seed"] = seed
        selected: list[tuple[Path, bytes, str]] = []
        patients: dict[str, str] = {}
        for path in fhir_files:
            name = path.relative_to(source).as_posix()

            def prepare(path: Path = path, name: str = name) -> dict[str, Any]:
                if path.stat().st_size > 100 * 1024 * 1024 or file_checksum(path) != current[name]:
                    raise ValueError("source_changed_during_import")
                # Provider catalogs are unsupported supplements, not patient bundles.
                raw = json.loads(path.read_bytes())
                identifiers = [
                    e.get("resource", {}).get("id")
                    for e in raw.get("entry", [])
                    if e.get("resource", {}).get("resourceType") == "Patient"
                ]
                if not identifiers:
                    return {"status": "not_applicable", "reason": "no_patient_in_bundle"}
                if len(identifiers) != 1 or not isinstance(identifiers[0], str):
                    raise ValueError("conflicting_source_identity")
                content, dependencies = prepare_synthea(
                    path,
                    source / "synthea",
                    output / "sources",
                    settings.clinical_text_max_note_bytes,
                )
                for dependency in dependencies:
                    dependency_name = inventory(source / "synthea" / dependency["path"])
                    if current[dependency_name] != dependency["sha256"]:
                        raise ValueError("source_changed_during_import")
                digest = checksum(content)
                prior = patients.get(identifiers[0])
                if prior is not None and prior != digest:
                    raise ValueError("conflicting_source_identity")
                patients[identifiers[0]] = digest
                state = source_state.get(identifiers[0])
                generation = (
                    0
                    if state is None
                    else state["generation"] + int(state["fingerprint"] != digest)
                )
                content = revision_bundle(content, generation)
                immutable_write(output / "sources" / (checksum(content) + ".json"), content)
                source_state[identifiers[0]] = {
                    "fingerprint": digest,
                    "generation": generation,
                    "sha256": checksum(content),
                }
                save(source_state_path, source_state)
                digest = checksum(content)
                original_content = path.read_bytes()
                if checksum(original_content) != current[name]:
                    raise ValueError("source_changed_during_import")
                immutable_write(output / "originals" / (current[name] + ".json"), original_content)
                if prior is None and (
                    options.patient_limit is None or len(selected) < options.patient_limit
                ):
                    selected.append((path, content, digest))
                return {
                    "prepared_sha256": digest,
                    "dependencies": dependencies,
                    "duplicate": prior is not None,
                    "source_revision": generation,
                }

            outcome("preprocess_synthea", name, prepare)
        packages: list[Path] = []
        for kind_name, paths in xml_files.items():
            kind: ReferenceKind = "medlineplus" if kind_name == "medlineplus" else "mesh"
            records: dict[str, XmlRecord] = {}
            for path in paths:
                name = path.relative_to(source).as_posix()

                def extract(
                    path: Path = path,
                    kind: ReferenceKind = kind,
                    name: str = name,
                    records: dict[str, XmlRecord] = records,
                ) -> dict[str, Any]:
                    rows, excluded = read_xml(path, kind)
                    if file_checksum(path) != current[name]:
                        raise ValueError("source_changed_during_import")
                    for row in rows:
                        prior = records.get(row.identifier)
                        if prior is not None and prior.raw != row.raw:
                            raise ValueError("conflicting_source_identity")
                        records[row.identifier] = row
                    return {"supported_records": len(rows), "excluded_non_english": excluded}

                outcome("preprocess_" + kind, name, extract)
            chosen = sorted(records.values(), key=lambda r: r.identifier)
            if options.reference_limit is not None:
                chosen = chosen[: options.reference_limit]
            permission = (
                ROOT
                / "data/reference/permissions"
                / ("mesh.txt" if kind == "mesh" else "medlineplus-health-topics.txt")
            )
            packages.extend(publish_packages(chosen, kind, output / "packages", permission))
        if any(r["status"] == "failed" for r in report["results"]):
            raise ValueError("preprocessing_failed_no_canonical_writes")
        database_url = "sqlite:///" + (output / "canonical.sqlite").as_posix()
        config = Config(str(ROOT / "apps/backend/alembic.ini"))
        config.set_main_option("sqlalchemy.url", database_url)
        command.upgrade(config, "head")
        engine = create_sqlite_engine(database_url)
        embeddings = EmbeddingService(
            engine,
            create_embedding_provider(settings),
            output / "indexes",
            max_sources=settings.embedding_max_sources,
        )
        corpus = ReferenceCorpusService(engine, embeddings)
        dataset_id = "synthea-" + checksum(canonical([str(source), str(output)]))[:24]
        importer = FhirImportService(
            engine,
            max_bytes=100 * 1024 * 1024,
            text_import_root=output / "sources",
            max_note_bytes=settings.clinical_text_max_note_bytes,
            chunk_characters=settings.clinical_text_chunk_characters,
            chunk_overlap=settings.clinical_text_chunk_overlap,
        )
        for path, content, digest in selected:

            def import_patient(
                path: Path = path, content: bytes = content, digest: str = digest
            ) -> dict[str, Any]:
                imported = importer.import_bytes(
                    content,
                    original_filename=path.name,
                    source_locator=str(output / "sources" / (digest + ".json")),
                    dataset_id=dataset_id,
                    dataset_version="1",
                    synthetic_seed=seed,
                    synthetic_dataset=True,
                    actor_id="dataset-ingestion-cli",
                )
                if imported.status.value != "succeeded" or any(
                    r.status.value in {"unusable", "unavailable"} for r in imported.resources
                ):
                    return {**imported.model_dump(mode="json"), "validation_failed": True}
                return imported.model_dump(mode="json")

            outcome("canonical_patient", path.relative_to(source).as_posix(), import_patient)
        for package in packages:
            outcome(
                "canonical_reference",
                str(package.relative_to(output)),
                partial(_import_reference, corpus, package),
            )
        if any(r["status"] == "failed" for r in report["results"]):
            raise ValueError("canonical_import_failed_see_receipt")
        with Session(engine) as session:
            patient_ids = [
                UUID(p)
                for p in session.scalars(
                    select(PatientRecord.internal_id)
                    .join(
                        ImportManifestRecord,
                        PatientRecord.import_manifest_id == ImportManifestRecord.internal_id,
                    )
                    .where(ImportManifestRecord.dataset_id == dataset_id)
                )
            ]
            # Restore every retained version's bridges after rebuilding patient projections.
            corpora = [
                (r.corpus_id, r.corpus_version)
                for r in session.scalars(select(ReferenceCorpusRecord))
            ]
        try:
            driver = create_neo4j_driver(
                uri=options.graph_uri,
                username=settings.neo4j_username,
                password=settings.neo4j_password,
                timeout_seconds=settings.neo4j_timeout_seconds,
            )
            marker = output / "graph-initialized.json"
            if not marker.exists():
                count = driver.execute_query(
                    "MATCH (n:GraphEntity) RETURN count(n) AS count",
                    database_=settings.neo4j_database,
                ).records[0]["count"]
                if count:
                    raise ValueError("fresh_output_requires_empty_isolated_graph")
                save(marker, {"graph_uri": options.graph_uri, "database": settings.neo4j_database})
            repo = ReferenceGraphRepository(driver, database=settings.neo4j_database)
            graph = ReferenceGraphService(corpus, repo)
            for patient in patient_ids:
                outcome(
                    "patient_graph",
                    str(patient),
                    partial(_patient_graph, GraphSyncService(engine, repo), patient),
                )
            for corpus_id, version in corpora:
                outcome(
                    "reference_graph",
                    corpus_id + "@" + version,
                    partial(_reference_graph, graph, corpus_id, version),
                )
                for patient in patient_ids:
                    outcome(
                        "patient_reference_links",
                        f"{patient}:{corpus_id}@{version}",
                        partial(_reference_graph, graph, corpus_id, version, patient),
                    )
        except Exception as exc:
            report["results"].append(
                {
                    "stage": "graph",
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "error_code": "graph_unavailable_or_not_isolated",
                }
            )
        for patient in patient_ids:
            with Session(engine) as session:
                chunks = (
                    session.scalar(
                        select(func.count())
                        .select_from(ClinicalNoteChunkRecord)
                        .join(ClinicalNoteRecord)
                        .where(ClinicalNoteRecord.patient_id == str(patient))
                    )
                    or 0
                )
            if chunks:
                outcome(
                    "patient_index",
                    str(patient),
                    partial(_index, embeddings, EmbeddingScope(kind="patient", patient_id=patient)),
                )
            else:
                report["results"].append(
                    {
                        "stage": "patient_index",
                        "source": str(patient),
                        "status": "not_applicable",
                        "reason": "no_note_chunks",
                    }
                )
        for corpus_id, version in corpora:
            outcome(
                "reference_index",
                corpus_id + "@" + version,
                partial(
                    _index,
                    embeddings,
                    EmbeddingScope(kind="reference", corpus_id=corpus_id, corpus_version=version),
                ),
            )
        for name, digest in current.items():
            if file_checksum(source / name) != digest:
                raise ValueError("source_changed_during_import")
        report["status"] = (
            "passed"
            if selected and packages and all(r["status"] != "failed" for r in report["results"])
            else "failed"
        )
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        report["error_type"] = type(exc).__name__
        report["error_code"] = (
            str(exc)
            if isinstance(exc, ValueError)
            and str(exc)
            in {
                "preprocessing_failed_no_canonical_writes",
                "unambiguous_synthea_seed_required",
                "all_three_source_directories_require_supported_files",
                "source_changed_during_import",
            }
            else "dataset_processing_failed"
        )
    finally:
        if driver is not None:
            driver.close()
        if engine is not None:
            engine.dispose()
        report["finished_at"] = datetime.now(UTC).isoformat()
        report["step_counts"] = dict(Counter(r["status"] for r in report["results"]))
        save(receipt, report)
        # Inventory is a detection baseline, never a substitute for canonical gates.
        save(ledger_path, current)
    return report


def _index(embeddings: EmbeddingService, scope: EmbeddingScope) -> dict[str, Any]:
    indexed = embeddings.build(scope)
    reloaded = embeddings.get_index(scope, indexed.manifest.index_id)
    return {
        "index_id": str(reloaded.index_id),
        "vectors": reloaded.vector_count,
        "reused": indexed.reused,
        "faiss_sha256": reloaded.faiss_sha256,
        "model": reloaded.model.model_dump(mode="json"),
        "reload": "passed",
    }


def _import_reference(corpus: ReferenceCorpusService, path: Path) -> dict[str, Any]:
    return corpus.import_package(path).model_dump(mode="json")


def _patient_graph(service: GraphSyncService, patient: UUID) -> dict[str, Any]:
    return service.synchronize(patient_id=patient).model_dump(mode="json")


def _reference_graph(
    service: ReferenceGraphService, corpus_id: str, version: str, patient: UUID | None = None
) -> dict[str, Any]:
    return service.synchronize_reference(corpus_id, version, patient_id=patient).model_dump(
        mode="json"
    )
