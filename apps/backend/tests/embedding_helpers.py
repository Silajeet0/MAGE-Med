"""Synthetic SQLite sources and an explicitly nonsemantic isolated unit test double."""

from pathlib import Path
from time import perf_counter
from uuid import UUID

import numpy as np
from alembic import command
from alembic.config import Config
from mage_med_backend.database import create_sqlite_engine
from mage_med_backend.embeddings.service import EmbeddingService
from mage_med_backend.importing import ClinicalTextService, FhirImportService
from mage_med_contracts import SourceFormat
from mage_med_contracts.embeddings import EmbeddingModelSpec, EmbeddingModelStatus, EmbeddingScope
from mage_med_retrieval.embedding import EmbeddingBatch

ROOT = Path(__file__).resolve().parents[3]


class UnitProvider:
    """Fixed unit-test vectors only; this double cannot satisfy semantic acceptance."""

    spec = EmbeddingModelSpec(
        model_id="test-only/unit-fixture", revision="0" * 40, license="test-fixture", dimensions=3
    )
    batch_size = 2
    cpu_threads = 1
    calls = 0

    def status(self):
        return EmbeddingModelStatus(model=self.spec, status="loaded")

    def encode(self, texts):
        started = perf_counter()
        self.calls += 1
        vectors = np.zeros((len(texts), 3), dtype=np.float32)
        vectors[:, 0] = 1
        return EmbeddingBatch(vectors, (perf_counter() - started) * 1000, 0, [1] * len(texts))


def make_engine(tmp_path: Path, *, dataset_id: str = "mage-med-synthetic-r4"):
    database_url = f"sqlite:///{tmp_path / 'embedding.db'}"
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    engine = create_sqlite_engine(database_url)
    fixture = ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"
    report = FhirImportService(engine, max_bytes=1024 * 1024).import_bytes(
        fixture.read_bytes(),
        original_filename=fixture.name,
        source_locator="fixture://synthetic.json",
        dataset_id=dataset_id,
        synthetic_seed=20261123,
    )
    patient = next(
        item.normalized_id for item in report.resources if item.resource_type == "Patient"
    )
    notes = ROOT / "data/synthetic/clinical_text/synthetic_notes.json"
    note_bytes = notes.read_bytes()
    if dataset_id != "mage-med-synthetic-r4":
        encounter = next(
            item.normalized_id for item in report.resources if item.resource_type == "Encounter"
        )
        note_bytes = note_bytes.replace(
            b"9441a0a3-466d-5e01-9b73-6bfdd016ec69", str(patient).encode()
        )
        note_bytes = note_bytes.replace(
            b"3f27cfd9-2161-5959-96d6-54a1edc34571", str(encounter).encode()
        )
    ClinicalTextService(
        engine,
        max_upload_bytes=1024 * 1024,
        max_note_bytes=262144,
        max_notes=1000,
        chunk_characters=1000,
        chunk_overlap=100,
    ).import_bytes(
        note_bytes,
        source_format=SourceFormat.JSON,
        original_filename=notes.name,
        source_locator="fixture://synthetic_notes.json",
        dataset_id="mage-med-synthetic-clinical-text"
        if dataset_id == "mage-med-synthetic-r4"
        else dataset_id + "-notes",
        synthetic=True,
        synthetic_seed=20261123,
    )
    assert isinstance(patient, UUID)
    return engine, EmbeddingScope(kind="patient", patient_id=patient)


def make_service(tmp_path: Path):
    engine, scope = make_engine(tmp_path)
    provider = UnitProvider()
    return EmbeddingService(engine, provider, tmp_path / "indexes"), engine, scope, provider
