import csv
import io
import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.main import create_app

from conftest import AvailableConnectivity

ROOT = Path(__file__).resolve().parents[3]
FHIR = ROOT / "data/synthetic/fhir/r4/synthetic_patient_bundle.json"
pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("source_format", ["txt", "csv", "json"])
async def test_structured_patient_has_retrievable_scoped_note_chunks(
    settings: Settings, source_format: str
) -> None:
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(config, "head")
    app = create_app(settings, neo4j_connectivity=AvailableConnectivity())
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client,
    ):
        imported = await client.post(
            "/api/v1/import/fhir",
            files={
                "file": (FHIR.name, FHIR.read_bytes(), "application/fhir+json"),
            },
            data={"dataset_id": "notes-api-fhir", "synthetic_seed": "20261123"},
        )
        assert imported.status_code == 201
        patient_id = next(
            item["normalized_id"]
            for item in imported.json()["resources"]
            if item["resource_type"] == "Patient"
        )
        encounter_id = next(
            item["normalized_id"]
            for item in imported.json()["resources"]
            if item["resource_type"] == "Encounter"
        )
        original = (
            "  HISTORY:\r\nSYNTHETIC Cafe\u0301. No fever.  \r\n\r\n"
            "Assessment:\r\nUncertain history."
        )
        metadata = {
            "id": "api-structured-note",
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "note_type": "progress",
            "authored_at": "2026-01-15T15:00:00+05:30",
            "source_label": "SYNTHETIC fixture; not clinician-authored",
            "text": original,
        }
        form = {
            "dataset_id": "notes-api-text",
            "dataset_version": "2",
            "synthetic": "true",
            "synthetic_seed": "20261123",
        }
        if source_format == "txt":
            content = original.encode()
            media = "text/plain"
            form.update(
                {key: value for key, value in metadata.items() if key not in {"text", "id"}}
            )
            form["note_id"] = metadata["id"]
        elif source_format == "csv":
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=list(metadata))
            writer.writeheader()
            writer.writerow(metadata)
            content, media = buffer.getvalue().encode(), "text/csv"
        else:
            content, media = json.dumps(metadata).encode(), "application/json"
        files = {"file": (f"notes.{source_format}", content, media)}
        first = await client.post("/api/v1/import/text", files=files, data=form)
        assert first.status_code == 201, first.text
        note_id = first.json()["notes"][0]["note_id"]
        path = f"/api/v1/patients/{patient_id}/notes/{note_id}"
        note_response = await client.get(path)
        assert note_response.status_code == 200
        note = note_response.json()
        assert note["original_text"] == original
        assert (
            note["text"] == "HISTORY:\nSYNTHETIC Café. No fever.\n\nAssessment:\nUncertain history."
        )
        assert note["source_note_id"] == metadata["id"]
        assert note["dataset_id"] == "notes-api-text" and note["dataset_version"] == "2"
        assert note["timestamp"] == "2026-01-15T09:30:00Z"
        assert note["timestamp_basis"] == "authored_at"
        assert note["provenance"]["importer_version"] == "1.1.0"
        assert note["provenance"]["synthetic"] is True and note["synthetic"] is True
        assert len(note["chunks"]) == 2
        for chunk in note["chunks"]:
            response = await client.get(path + "/chunks/" + chunk["chunk_id"])
            assert response.status_code == 200
            value = response.json()
            assert value["text"] == note["text"][value["start_offset"] : value["end_offset"]]
            assert value["chunker_version"] == "structure-1.0.0"
            assert value["original_start_offset"] is not None
            assert value["source_artifact_id"] == note["source_artifact_id"]
            assert value["note_id"] == note_id and value["patient_id"] == patient_id
            assert value["dataset_id"] == "notes-api-text" and value["synthetic"] is True
        listed = await client.get(f"/api/v1/patients/{patient_id}/notes")
        assert listed.status_code == 200 and listed.json()["page"]["total"] == 2
        assert any(
            item["note_id"] == note_id and item["synthetic"] is True
            for item in listed.json()["items"]
        )
        context = await client.get(f"/api/v1/patients/{patient_id}/clinical-context")
        assert any(
            item["record_type"] == "observation" for item in context.json()["structured_records"]
        )
        replay = await client.post("/api/v1/import/text", files=files, data=form)
        assert replay.status_code == 200 and replay.json()["idempotent_replay"] is True
        assert replay.json()["import_id"] == first.json()["import_id"]
        assert (await client.get(path)).json()["chunks"] == note["chunks"]
        wrong = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        chunk_path = path + "/chunks/" + note["chunks"][0]["chunk_id"]
        for scoped_path in (path, chunk_path, f"/api/v1/patients/{patient_id}/clinical-context"):
            assert (
                await client.get(scoped_path, headers={"X-Patient-Scope": wrong})
            ).status_code == 403
        assert (await client.get(chunk_path.replace(patient_id, wrong))).status_code == 404
        assert (await client.get(path + "/chunks/" + wrong)).status_code == 404
        other_note_id = next(
            item["note_id"] for item in listed.json()["items"] if item["note_id"] != note_id
        )
        assert (await client.get(chunk_path.replace(note_id, other_note_id))).status_code == 404
        second = await client.post(
            "/api/v1/import/fhir",
            files={
                "file": (
                    "other.json",
                    b'{"resourceType":"Patient","id":"other-synthetic","meta":{"tag":[{"code":"SYNTHETIC"}]}}',
                    "application/json",
                )
            },
            data={"dataset_id": "notes-api-fhir", "synthetic_seed": "20261123"},
        )
        assert second.status_code == 201
        other_patient_id = second.json()["resources"][0]["normalized_id"]
        assert (
            await client.get(chunk_path.replace(patient_id, other_patient_id))
        ).status_code == 404
        assert (await client.get(path.replace(patient_id, other_patient_id))).status_code == 404


async def test_upload_unknown_patient_needs_explicit_unlinked_flag(settings: Settings) -> None:
    config = Config(ROOT / "apps/backend/alembic.ini")
    config.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(config, "head")
    app = create_app(settings, neo4j_connectivity=AvailableConnectivity())
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
    ):
        files = {"file": ("orphan.txt", b"SYNTHETIC missing-reference document.", "text/plain")}
        form = {
            "patient_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "synthetic": "true",
            "synthetic_seed": "20261123",
        }
        assert (await client.post("/api/v1/import/text", files=files, data=form)).status_code == 422
        imported = await client.post(
            "/api/v1/import/text", files=files, data={**form, "allow_unlinked": "true"}
        )
        assert imported.status_code == 201
        outcome = imported.json()["notes"][0]
        assert outcome["status"] == "unlinked" and outcome["unlinked_authorized"] is True
        assert outcome["requested_patient_id"] == form["patient_id"]
        assert outcome["patient_id"] is None
