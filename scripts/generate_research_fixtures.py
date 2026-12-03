"""Write fixed software-research labels. Never call retrieval, generation or scoring."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "data/synthetic/research_evaluation/v1"


def write(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    cases = {
        "schema_version": "1.0.0",
        "synthetic": True,
        "cases": [
            {
                "case_id": "glycemia_conflict",
                "question": (
                    "What HbA1c 4548-4 findings and conflicts appear in the fictional 2026 records?"
                ),
                "as_of": "2026-01-16T00:00:00Z",
                "date_from": "2026-01-15T00:00:00Z",
                "expected_sources": [
                    {"record_type": "observation", "locator_suffix": "#entry/3"},
                    {"record_type": "observation", "resource_id": "synthetic-conflicting-hba1c"},
                ],
                "expected_conflict_codes": ["potential_measurement_conflict"],
            },
            {
                "case_id": "allergy_polarity",
                "question": "Find the fictional notes reporting and denying penicillin allergy.",
                "as_of": "2026-01-16T00:00:00Z",
                "date_from": "2026-01-15T00:00:00Z",
                "expected_sources": [
                    {
                        "record_type": "clinical_note_chunk",
                        "resource_id": "synthetic-demo-polarity-positive",
                    },
                    {
                        "record_type": "clinical_note_chunk",
                        "resource_id": "synthetic-demo-polarity-negative",
                    },
                ],
                "expected_conflict_codes": ["potential_text_conflict"],
            },
            {
                "case_id": "before_later_notes",
                "question": (
                    "Which fictional HbA1c 4548-4 results were clinically dated before "
                    "09:00 on January 15, 2026?"
                ),
                "as_of": "2026-01-15T09:00:00Z",
                "date_from": "2026-01-15T00:00:00Z",
                "expected_sources": [
                    {"record_type": "observation", "locator_suffix": "#entry/3"},
                    {"record_type": "observation", "resource_id": "synthetic-conflicting-hba1c"},
                ],
                "expected_conflict_codes": ["potential_measurement_conflict"],
            },
            {
                "case_id": "old_history_not_current",
                "question": (
                    "Find fictional historical clinical history and current 2026 encounter notes."
                ),
                "as_of": "2026-01-16T00:00:00Z",
                "date_from": "2026-01-15T00:00:00Z",
                "expected_sources": [
                    {"record_type": "clinical_note_chunk", "locator_suffix": "#entry/6"}
                ],
                "expected_conflict_codes": [],
            },
            {
                "case_id": "historical_condition",
                "question": "Find the fictional historical type 2 diabetes condition as of 2025.",
                "as_of": "2025-01-16T00:00:00Z",
                "date_from": None,
                "expected_sources": [{"record_type": "condition", "locator_suffix": "#entry/2"}],
                "historical_allowed": [{"record_type": "condition", "locator_suffix": "#entry/2"}],
                "expected_conflict_codes": [],
            },
        ],
    }
    payload = (json.dumps(cases, ensure_ascii=True, indent=2) + "\n").encode()
    (root / "retrieval_cases.json").write_bytes(payload)
    names = [
        "data/synthetic/clinical_demo/v1/patient_bundle.json",
        "data/synthetic/clinical_demo/v1/notes.json",
        "data/synthetic/evidence_verification/v1/manifest.json",
        "data/synthetic/evidence_verification/v1/sources.json",
        "data/synthetic/evidence_verification/v1/cases.json",
    ]
    files = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in names}
    files["data/synthetic/research_evaluation/v1/retrieval_cases.json"] = hashlib.sha256(
        payload
    ).hexdigest()
    manifest = {
        "schema_version": "1.0.0",
        "version": "1.0.0",
        "synthetic": True,
        "purpose": "software_research_not_clinical_ground_truth",
        "files": files,
        "fixed_settings": {
            "schema_version": "1.0.0",
            "seed": 20261202,
            "repeats": 1,
            "top_k": 4,
            "bootstrap_samples": 2000,
            "llm_output_tokens": 512,
            "workflow_output_tokens": 768,
            "experiments": [1, 2, 3, 4, 5, 6],
            "run_live": False,
        },
    }
    (root / "manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    write(TARGET)
