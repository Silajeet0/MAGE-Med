"""Shared real synthetic setup and owned process helpers, usable by installed CLIs."""

import hashlib
import json
import math
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from alembic import command
from alembic.config import Config
from httpx2 import Client, HTTPError
from mage_med_contracts import SourceFormat
from mage_med_contracts.embeddings import EmbeddingScope
from mage_med_knowledge_graph import Neo4jGraphRepository, create_neo4j_driver
from sqlalchemy import Engine

from mage_med_backend.config import Settings
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings import create_embedding_provider
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.graph_sync import GraphSyncService
from mage_med_backend.importing import ClinicalTextService, FhirImportService
from mage_med_backend.retrieval.store import RetrievalStore

ROOT = Path(__file__).resolve().parents[4]
CASE = ROOT / "data/synthetic/clinical_demo/v1"


def load_case() -> dict[str, Any]:
    manifest: dict[str, Any] = json.loads((CASE / "manifest.json").read_bytes())
    if manifest["synthetic"] is not True or manifest["contains_real_patient_data"] is not False:
        raise ValueError("demo_requires_synthetic_manifest")
    for item in manifest["files"]:
        path = (CASE / item["path"]).resolve()
        if (
            not path.is_relative_to(CASE)
            or hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]
        ):
            raise ValueError("demo_fixture_checksum_mismatch")
    return manifest


def import_sources(engine: Engine, settings: Settings, manifest: dict[str, Any]) -> None:
    """Import the committed two-modality case with real parsers and replay checks."""
    fhir = FhirImportService(engine, max_bytes=settings.fhir_max_upload_bytes)
    text = ClinicalTextService(
        engine,
        max_upload_bytes=settings.clinical_text_max_upload_bytes,
        max_note_bytes=settings.clinical_text_max_note_bytes,
        max_notes=settings.clinical_text_max_notes,
        chunk_characters=settings.clinical_text_chunk_characters,
        chunk_overlap=settings.clinical_text_chunk_overlap,
    )
    replays = []
    for _ in range(2):
        fhir_report = fhir.import_bytes(
            (CASE / "patient_bundle.json").read_bytes(),
            original_filename="patient_bundle.json",
            source_locator="synthetic://clinical_demo/v1/patient_bundle.json",
            dataset_id=manifest["fhir_dataset_id"],
            dataset_version="1.0.0",
            synthetic_seed=manifest["seed"],
        )
        text_report = text.import_bytes(
            (CASE / "notes.json").read_bytes(),
            source_format=SourceFormat.JSON,
            original_filename="notes.json",
            source_locator="synthetic://clinical_demo/v1/notes.json",
            dataset_id=manifest["text_dataset_id"],
            dataset_version="1.0.0",
            synthetic=True,
            synthetic_seed=manifest["seed"],
        )
        replays.append(fhir_report.idempotent_replay and text_report.idempotent_replay)
    if replays != [False, True]:
        raise ValueError("demo_import_replay_failed")


def prepare(settings: Settings, manifest: dict[str, Any]) -> dict[str, Any]:
    """Migrate isolated SQLite, import twice to prove replay, and build real projections."""
    config = Config(str(ROOT / "apps/backend/alembic.ini"))
    config.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(settings.database_url)
    driver = create_neo4j_driver(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        timeout_seconds=settings.neo4j_timeout_seconds,
    )
    try:
        import_sources(engine, settings, manifest)
        patient = UUID(manifest["patient_id"])
        scope = EmbeddingScope(kind="patient", patient_id=patient)
        # Cached weights only. No fixture vectors or fallback embedding provider.
        index = EmbeddingService(
            engine, create_embedding_provider(settings), settings.embedding_index_root
        ).build(scope)
        graph = GraphSyncService(
            engine, Neo4jGraphRepository(driver, database=settings.neo4j_database)
        ).synchronize(patient_id=patient)
        return {
            "idempotent_import_replay": True,
            "index": index.model_dump(mode="json"),
            "graph": graph.model_dump(mode="json"),
            "source_fingerprint": RetrievalStore(engine).snapshot(patient).fingerprint,
        }
    finally:
        driver.close()
        engine.dispose()


def port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def worker(
    stack: ExitStack,
    directory: Path,
    name: str,
    args: list[str],
    env: dict[str, str],
    ready_url: str,
    *,
    startup_timeout_seconds: float = 30,
) -> None:
    if not math.isfinite(startup_timeout_seconds) or not 0.05 <= startup_timeout_seconds <= 120:
        raise ValueError("worker_startup_timeout_invalid")
    endpoint = urlsplit(ready_url)
    if endpoint.scheme != "http" or endpoint.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("worker_readiness_endpoint_must_be_loopback_http")
    # A response from a pre-existing listener is not proof our child started.
    # Leave the unrelated process untouched and report the occupied port.
    try:
        with socket.create_connection(
            (endpoint.hostname, endpoint.port or 80), timeout=min(0.1, startup_timeout_seconds)
        ):
            pass
    except OSError:
        pass
    else:
        raise RuntimeError(f"{name}_port_in_use")
    log = stack.enter_context((directory / f"{name}.log").open("wb"))
    creation_flags = 0
    executable = sys.executable
    child_env = dict(env)
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW
        if sys.prefix != sys.base_prefix:
            # Match CPython's venv launcher contract, without its extra process:
            # getpath uses this value for venv discovery and sys.executable.
            # Popen then owns the real server PID, so handle-based termination
            # closes its socket without privileged process-tree enumeration.
            base_executable = getattr(sys, "_base_executable", None)
            if not isinstance(base_executable, str) or not base_executable:
                raise RuntimeError("worker_venv_base_executable_unavailable")
            executable = base_executable
            child_env["__PYVENV_LAUNCHER__"] = sys.executable
    process = subprocess.Popen(
        [executable, *args],
        cwd=ROOT,
        env=child_env,
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=creation_flags,
    )
    stack.callback(stop, process)
    with Client(trust_env=False, timeout=1) as client:
        deadline = time.monotonic() + startup_timeout_seconds
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"{name}_startup_failed")
            try:
                remaining = max(0.01, deadline - time.monotonic())
                if client.get(ready_url, timeout=min(1, remaining)).status_code == 200:
                    return
            except HTTPError:
                pass
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
    raise RuntimeError(f"{name}_startup_timeout")
