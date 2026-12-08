"""Synthetic regression cases for the supplied Synthea export shapes."""

import copy
import json
from pathlib import Path

import pytest
from mage_med_backend.persistence import (
    MedicationRequestRecord,
    ObservationRecord,
    PatientRecord,
    SourceResourceMappingRecord,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.backend.tests.test_fhir_import_service import VALID_FIXTURE, _service


@pytest.mark.parametrize("representation", ["coded", "panel", "large_panel", "quantity"])
def test_synthea_values_provenance_and_replay(tmp_path: Path, representation: str) -> None:
    service, engine = _service(tmp_path)
    payload = json.loads(VALID_FIXTURE.read_bytes())
    for entry in payload["entry"]:
        entry["resource"].get("meta", {}).pop("tag", None)
    observation = payload["entry"][3]["resource"]
    original_quantity = observation.pop("valueQuantity")
    observation.pop("referenceRange", None)
    if representation == "coded":
        observation["valueCodeableConcept"] = {
            "coding": [
                {
                    "system": "http://snomed.info/sct",
                    "code": "266919005",
                    "display": "Never smoked tobacco",
                }
            ]
        }
    elif representation in {"panel", "large_panel"}:
        observation["component"] = [
            {"code": {"text": "Synthetic component"}, "valueQuantity": original_quantity}
        ]
        if representation == "large_panel":
            observation["component"] *= 30
    else:
        observation["valueQuantity"] = original_quantity
    medication = next(
        e["resource"]
        for e in payload["entry"]
        if e["resource"]["resourceType"] == "MedicationRequest"
    )
    concept = medication.pop("medicationCodeableConcept")
    medication["medicationReference"] = {"reference": "urn:uuid:synthetic-medication"}
    payload["entry"].append(
        {
            "fullUrl": "urn:uuid:synthetic-medication",
            "resource": {
                "resourceType": "Medication",
                "id": "synthetic-medication",
                "code": concept,
            },
        }
    )
    content = json.dumps(payload).encode()
    kwargs = dict(
        original_filename="synthetic.json",
        source_locator="fixture://synthetic.json",
        dataset_id="synthea-regression",
        synthetic_seed=43,
        synthetic_dataset=True,
    )
    first = service.import_bytes(content, **kwargs)
    assert first.record_counts == {"imported": 7, "unsupported": 1}
    assert service.import_bytes(content, **kwargs).idempotent_replay
    with Session(engine) as session:
        patient = session.scalar(select(PatientRecord))
        stored = session.scalar(select(ObservationRecord))
        drug = session.scalar(select(MedicationRequestRecord))
        assert patient and patient.provenance["synthetic"] is True
        assert stored and stored.provenance["seed"] == 43
        assert stored.provenance["transformation_version"] == "1.1.0"
        if representation == "quantity":
            assert stored.value_quantity is not None and stored.value_text is None
        else:
            assert json.loads(stored.value_text) == {
                k: v for k, v in observation.items() if k in {"component", "valueCodeableConcept"}
            }
        assert drug and drug.medication["code"] == concept["coding"][0]["code"]
        mapping = session.scalar(
            select(SourceResourceMappingRecord).where(
                SourceResourceMappingRecord.resource_type == "Observation"
            )
        )
        assert mapping.original_resource == observation
    engine.dispose()


def test_invalid_medication_target_and_ambiguous_observation_fail_safely(tmp_path: Path) -> None:
    service, engine = _service(tmp_path)
    payload = json.loads(VALID_FIXTURE.read_bytes())
    observation = payload["entry"][3]["resource"]
    observation["component"] = [
        {
            "code": {"text": "Synthetic component"},
            "valueQuantity": copy.deepcopy(observation["valueQuantity"]),
        }
    ]
    drug = next(
        e["resource"]
        for e in payload["entry"]
        if e["resource"]["resourceType"] == "MedicationRequest"
    )
    drug.pop("medicationCodeableConcept")
    drug["medicationReference"] = {"reference": payload["entry"][0]["fullUrl"]}
    report = service.import_bytes(
        json.dumps(payload).encode(),
        original_filename="bad.json",
        source_locator="fixture://bad.json",
        synthetic_seed=43,
    )
    assert report.record_counts["unusable"] == 2
    with Session(engine) as session:
        assert session.scalar(select(ObservationRecord)) is None
        assert session.scalar(select(MedicationRequestRecord)) is None
    engine.dispose()


def test_oversized_panel_is_reported_and_original_resource_is_retained(tmp_path: Path) -> None:
    service, engine = _service(tmp_path)
    payload = json.loads(VALID_FIXTURE.read_bytes())
    observation = payload["entry"][3]["resource"]
    quantity = observation.pop("valueQuantity")
    observation["component"] = [
        {"code": {"text": "Synthetic bounded panel item"}, "valueQuantity": quantity}
    ] * 200
    report = service.import_bytes(
        json.dumps(payload).encode(),
        original_filename="bounded.json",
        source_locator="fixture://bounded.json",
        synthetic_seed=43,
    )
    assert report.record_counts["unusable"] == 1
    with Session(engine) as session:
        assert session.scalar(select(ObservationRecord)) is None
        mapping = session.scalar(
            select(SourceResourceMappingRecord).where(
                SourceResourceMappingRecord.resource_type == "Observation"
            )
        )
        assert mapping.original_resource["component"] == observation["component"]
    engine.dispose()
