"""Checksum-verified fixture loading and actual labeled-outcome comparison."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import UUID

from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import VerificationReport, VerificationRequest
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver, digest
from pydantic import BaseModel, ConfigDict, Field


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FixtureManifest(FixtureModel):
    schema_version: Literal["1.0.0"]
    fixture_version: Literal["1.0.0"]
    generator_version: Literal["verification-fixtures-1.0.0"]
    seed: Literal[20261124]
    synthetic: Literal[True]
    purpose: Literal["software_integrity_not_clinical_ground_truth"]
    case_count: int = Field(ge=20, le=256)
    files: dict[str, str]
    base_fixtures: dict[str, str]


class SourceCatalog(FixtureModel):
    schema_version: Literal["1.0.0"]
    synthetic: Literal[True]
    sources: list[RetrievedEvidence] = Field(min_length=1, max_length=128)


class ExpectedOutcome(FixtureModel):
    outcome: Literal["rejected", "requires_human_review"]
    error_codes: list[str]
    warning_codes: list[str]
    available_source_ids: list[UUID]
    claim_outcomes: dict[str, Literal["rejected", "requires_human_review"]]


class EvaluationCase(FixtureModel):
    case_id: str
    categories: list[str]
    patient_id: UUID
    request: VerificationRequest
    expected: ExpectedOutcome


class CaseBundle(FixtureModel):
    schema_version: Literal["1.0.0"]
    fixture_version: Literal["1.0.0"]
    synthetic: Literal[True]
    cases: list[EvaluationCase] = Field(min_length=20, max_length=256)


REQUIRED_CATEGORIES = frozenset(
    {
        "normal_retrieval",
        "past_conditions",
        "outdated_observations",
        "contradictory_notes",
        "missing_lab_values",
        "unsupported_claims",
        "wrong_patient_citations",
        "incomplete_evidence",
        "prompt_injection",
    }
)


def load_suite(root: Path) -> tuple[FixtureManifest, SourceCatalog, CaseBundle]:
    root = root.resolve()
    manifest = FixtureManifest.model_validate_json((root / "manifest.json").read_bytes())
    if set(manifest.files) != {"sources.json", "cases.json"}:
        raise ValueError("fixture files must match the versioned allowlist")
    payloads = {}
    for name, expected in manifest.files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError("fixture file escapes its root")
        data = path.read_bytes()
        if len(data) > 4 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("fixture checksum/size verification failed")
        payloads[name] = data
    catalog = SourceCatalog.model_validate_json(payloads["sources.json"])
    cases = CaseBundle.model_validate_json(payloads["cases.json"])
    if not all(item.synthetic for item in catalog.sources):
        raise ValueError("evaluation catalog must be explicitly synthetic")
    if (
        len(cases.cases) != manifest.case_count
        or len({item.case_id for item in cases.cases}) != manifest.case_count
    ):
        raise ValueError("fixture case counts/identities disagree")
    if not REQUIRED_CATEGORIES.issubset(
        {category for case in cases.cases for category in case.categories}
    ):
        raise ValueError("fixture suite does not cover required categories")
    return manifest, catalog, cases


def compare(report: VerificationReport, expected: ExpectedOutcome) -> list[str]:
    actual = {
        "outcome": report.outcome,
        "error_codes": sorted({item.code for item in report.issues if item.severity == "error"}),
        "warning_codes": sorted(
            {item.code for item in report.issues if item.severity == "warning"}
        ),
        "available_source_ids": sorted(
            {str(item.evidence_id) for item in report.sources if item.status == "available"}
        ),
        "claim_outcomes": {item.claim_id: item.outcome for item in report.claims},
    }
    desired = expected.model_dump(mode="json")
    for key in ("error_codes", "warning_codes", "available_source_ids"):
        desired[key] = sorted(desired[key])
    return [key for key in actual if actual[key] != desired[key]]


def evaluate(root: Path) -> dict[str, object]:
    started = perf_counter()
    manifest, catalog, cases = load_suite(root)
    verifier, resolver = EvidenceVerifier(), CatalogResolver(catalog.sources)
    results = []
    for case in cases.cases:
        report = verifier.verify(
            case.patient_id, case.request, resolver, context_origin="versioned_synthetic_fixture"
        )
        differences = compare(report, case.expected)
        results.append(
            {
                "case_id": case.case_id,
                "categories": case.categories,
                "status": "passed" if not differences else "failed",
                "mismatched_fields": differences,
                "report": report.model_dump(mode="json"),
            }
        )
    matched = sum(result["status"] == "passed" for result in results)
    return {
        "schema_version": "1.0.0",
        "fixture_version": manifest.fixture_version,
        "suite_sha256": digest(manifest.model_dump(mode="json")),
        "status": "run" if matched == len(results) else "failed",
        "scope": "deterministic_source_integrity_only",
        "synthetic": True,
        "run_at": datetime.now(UTC).isoformat(),
        "elapsed_ms": (perf_counter() - started) * 1000,
        "case_count": len(results),
        "matched_expected_outcomes": matched,
        "failed_cases": len(results) - matched,
        "results": results,
        "clinical_performance": "not_evaluated",
    }
