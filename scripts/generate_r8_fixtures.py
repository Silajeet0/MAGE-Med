"""Deterministic source-annotated R8 extension; never modifies v1 fixtures."""

import copy
import hashlib
import json
from pathlib import Path

from mage_med_evaluation.r8_models import StudySettings

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "data/synthetic/research_evaluation/v2"


def write(destination: Path = DESTINATION) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    original = json.loads(
        (ROOT / "data/synthetic/clinical_demo/v1/patient_bundle.json").read_bytes()
    )
    patient = copy.deepcopy(original["entry"][0])
    encounter = copy.deepcopy(original["entry"][1])
    encounter["fullUrl"] = "urn:uuid:aaaaaaaa-0000-4000-8000-000000000001"
    encounter["resource"]["id"] = "aaaaaaaa-0000-4000-8000-000000000001"
    encounter["resource"]["period"] = {
        "start": "2025-01-15T09:00:00Z",
        "end": "2025-01-15T09:30:00Z",
    }
    observation = copy.deepcopy(original["entry"][3])
    observation["fullUrl"] = "urn:uuid:aaaaaaaa-0000-4000-8000-000000000002"
    observation["resource"].update(
        id="r8-prior-hba1c", effectiveDateTime="2025-01-15T08:45:00Z", issued="2025-01-15T09:05:00Z"
    )
    observation["resource"]["encounter"]["reference"] = encounter["fullUrl"]
    observation["resource"]["valueQuantity"]["value"] = 5.8
    supplement = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [patient, encounter, observation],
    }
    (destination / "prior_encounter.json").write_text(
        json.dumps(supplement, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    prior = json.loads(
        (ROOT / "data/synthetic/research_evaluation/v1/retrieval_cases.json").read_bytes()
    )
    cases = []
    for old in prior["cases"]:
        cases.append(
            {
                "case_id": old["case_id"],
                "split": "development",
                "query": old["question"],
                "as_of": old["as_of"],
                "date_from": old.get("date_from"),
                "patient_sources": old["expected_sources"],
                "evidence_types": sorted(
                    {
                        "unstructured_clinical_text"
                        if source["record_type"] == "clinical_note_chunk"
                        else "structured_clinical_data"
                        for source in old["expected_sources"]
                    }
                ),
                "expected_behavior": (
                    "Return annotated source identities within the explicit "
                    "clinical-time window; preserve conflicts/missingness."
                ),
                "annotation_rationale": (
                    "Inherited v1 author annotations against explicit FHIR "
                    "entry/resource IDs or note IDs; previously exposed development "
                    "cases, not held-out patients."
                ),
                "temporal": True,
            }
        )
    additions = [
        (
            "reference_hba1c",
            "development",
            "Hemoglobin A1C average blood glucose over two to three months",
            "hba1c",
            (
                "A hemoglobin A1C (HbA1C) test is a blood test that shows your "
                "average level of blood glucose, also called blood sugar, over "
                "the past two to three months."
            ),
            True,
        ),
        (
            "reference_ketones",
            "held_out_question",
            "ketones in blood fat energy test",
            "ketones",
            (
                "A ketones in blood test measures the level of ketones in your "
                "blood. Ketones are acids that your body makes when it breaks "
                "down fat for energy."
            ),
            True,
        ),
        (
            "reference_insulin",
            "held_out_question",
            "insulin pancreas hormone glucose blood energy",
            "insulin",
            (
                "An insulin in blood test measures the amount of insulin in a "
                "sample of your blood. Insulin is a hormone that your pancreas "
                "makes."
            ),
            False,
        ),
        (
            "reference_glucose",
            "held_out_question",
            "blood glucose test measures sugar energy",
            "blood-glucose",
            (
                "A blood glucose test measures the glucose levels in your blood. "
                "Glucose is a type of sugar."
            ),
            False,
        ),
    ]
    for identifier, split, query, document, quote, knowledge in additions:
        text = (
            ROOT / f"data/reference/medlineplus-diabetes/1.0.0/documents/{document}.md"
        ).read_text(encoding="utf-8")
        if quote not in text:
            raise ValueError("independent_source_annotation_unresolved")
        cases.append(
            {
                "case_id": identifier,
                "split": split,
                "query": query,
                "as_of": "2026-12-03T00:00:00Z",
                "date_from": "2026-01-15T00:00:00Z",
                "patient_sources": [
                    {
                        "record_type": "observation",
                        "resource_id": "30e7c8fa-d205-5b43-9a66-131387fcbb9c",
                    },
                    {
                        "record_type": "clinical_note_chunk",
                        "resource_id": "synthetic-consultation-2026",
                    },
                ],
                "reference_sources": [
                    {
                        "document": document,
                        "quote": quote,
                        "rationale": (
                            "Manually selected introductory definition in the stored NLM "
                            "source; exact quoted character range is the relevance "
                            "annotation, independent of returned ranks or model output."
                        ),
                    }
                ],
                "evidence_types": [
                    "structured_clinical_data",
                    "unstructured_clinical_text",
                    "reference_knowledge",
                ],
                "expected_behavior": (
                    "Retrieve the public definition and keep it separate from "
                    "fictional HbA1c observations. Missing patient "
                    "ketone/insulin/glucose measurements remain missing; reference "
                    "knowledge establishes no patient finding."
                ),
                "annotation_rationale": (
                    "FHIR HbA1c observation and consultation note are paired patient "
                    "anchors, not evidence of ketone/insulin findings. Reference "
                    "labels come directly from the NLM document, not from a retriever."
                ),
                "knowledge": knowledge,
            }
        )
    cases.append(
        {
            "case_id": "prior_encounter_hba1c",
            "split": "held_out_question",
            "query": "Hemoglobin A1c 4548-4 value at the fictional January 2025 encounter",
            "as_of": "2025-01-16T00:00:00Z",
            "date_from": "2025-01-15T00:00:00Z",
            "patient_sources": [{"record_type": "observation", "resource_id": "r8-prior-hba1c"}],
            "evidence_types": ["structured_clinical_data"],
            "temporal": True,
            "expected_behavior": (
                "Return the explicit synthetic 2025 observation 5.8 percent; "
                "exclude 2026 values from this window."
            ),
            "annotation_rationale": (
                "Additional clearly fictional prior encounter/observation in "
                "prior_encounter.json; source labels precede retrieval. Same "
                "patient, not an independent clinical case."
            ),
        }
    )
    paths = [
        "data/synthetic/clinical_demo/v1/patient_bundle.json",
        "data/synthetic/clinical_demo/v1/notes.json",
        "data/synthetic/research_evaluation/v1/retrieval_cases.json",
        "data/reference/medlineplus-diabetes/1.0.0/manifest.json",
        "data/synthetic/evidence_verification/v1/manifest.json",
        "data/synthetic/evidence_verification/v1/cases.json",
        "data/synthetic/evidence_verification/v1/sources.json",
    ]
    files = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in paths}
    files["prior_encounter.json"] = hashlib.sha256(
        (destination / "prior_encounter.json").read_bytes()
    ).hexdigest()
    manifest = {
        "settings": StudySettings(
            version="r8-2.0.1", metric_version="ranked-source-2.0.1"
        ).model_dump(mode="json"),
        "version": "2.0.1",
        "synthetic": True,
        "contains_real_patient_data": False,
        "files": files,
        "cases": cases,
        "annotation_method": (
            "Human-readable source selections authored before R8 execution: "
            "inherited v1 FHIR/note identities plus NLM exact source quotes. "
            "Chunk labels resolve from independently annotated character "
            "ranges, never retrieved results."
        ),
        "limitations": [
            (
                "One synthetic chart, two encounters; no clinical ground truth or "
                "independent patients."
            ),
            (
                "Six development and four held-out questions share the same "
                "chart/corpus; question holdout is not patient holdout."
            ),
            (
                "Four public NLM definitions are narrow source relevance "
                "annotations, not exhaustive expert judgments or guidelines."
            ),
            (
                "No prompt/settings tuning on the frozen held-out questions; "
                "safety fixtures remain exposed development tests."
            ),
        ],
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    write()
