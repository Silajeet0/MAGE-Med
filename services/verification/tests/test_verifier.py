from pathlib import Path
from uuid import UUID

import pytest
from mage_med_contracts.verification import VerificationIssue, VerificationRequest
from mage_med_evaluation.runner import compare, load_suite
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver, SourceResolution, content_digest

ROOT = Path(__file__).resolve().parents[3]
MANIFEST, CATALOG, BUNDLE = load_suite(ROOT / "data/synthetic/evidence_verification/v1")


@pytest.mark.parametrize("case", BUNDLE.cases, ids=lambda case: case.case_id)
def test_versioned_expected_sources_and_outcomes(case):
    report = EvidenceVerifier().verify(
        case.patient_id,
        case.request,
        CatalogResolver(CATALOG.sources),
        context_origin="versioned_synthetic_fixture",
    )
    assert compare(report, case.expected) == []
    assert report.factual_entailment == "requires_human_review"
    assert all(item.factual_entailment == "requires_human_review" for item in report.claims)
    assert report.human_review_required and report.review_status == "pending_clinician_review"


def test_reports_are_reproducible_with_explicit_clinical_clock():
    case = BUNDLE.cases[0]
    verifier, resolver = EvidenceVerifier(), CatalogResolver(CATALOG.sources)
    assert (
        verifier.verify(case.patient_id, case.request, resolver).model_dump_json()
        == verifier.verify(case.patient_id, case.request, resolver).model_dump_json()
    )


def test_claim_failure_does_not_taint_a_different_claim_using_same_valid_source():
    case = BUNDLE.cases[0]
    request = case.request.model_copy(
        update={
            "claims": [
                case.request.claims[0].model_copy(
                    update={"claim_id": "bad", "text": "This quote is absent."}
                ),
                case.request.claims[0].model_copy(update={"claim_id": "good"}),
            ]
        }
    )
    report = EvidenceVerifier().verify(case.patient_id, request, CatalogResolver(CATALOG.sources))
    assert [item.outcome for item in report.claims] == ["rejected", "requires_human_review"]


def test_unicode_source_hash_matches_the_established_store_contract():
    case = BUNDLE.cases[1]
    original = next(
        item for item in CATALOG.sources if item.evidence_id == case.request.evidence[0].evidence_id
    )
    fact = {**original.structured_fact, "value_unit": "µmol/L"}
    source = original.model_copy(
        update={
            "structured_fact": fact,
            "source": original.source.model_copy(
                update={"content_sha256": content_digest(None, fact)}
            ),
        }
    )
    from mage_med_contracts.verification import EvidenceReference

    request = case.request.model_copy(
        update={"evidence": [EvidenceReference.from_evidence(source)]}
    )
    report = EvidenceVerifier().verify(case.patient_id, request, CatalogResolver([source]))
    assert report.reference_integrity == "passed"


def test_unavailable_source_and_failing_hook_never_produce_a_pass():
    class Unavailable:
        def resolve(self, patient_id, reference):
            raise RuntimeError("private source details must not be exposed")

    class FailedRule:
        rule_id, version = "isolated_failure_test", "1.0.0"

        def evaluate(self, evidence, options):
            raise RuntimeError("private clinical content")

    case = BUNDLE.cases[0]
    unavailable = EvidenceVerifier().verify(case.patient_id, case.request, Unavailable())
    assert unavailable.outcome == "rejected" and unavailable.sources[0].status == "unavailable"
    failed = EvidenceVerifier((FailedRule(),)).verify(
        case.patient_id, case.request, CatalogResolver(CATALOG.sources)
    )
    assert failed.outcome == "rejected" and failed.rules[0].status == "failed"
    assert "private" not in unavailable.model_dump_json() + failed.model_dump_json()


def test_hook_cannot_modify_source_data_or_inject_foreign_evidence():
    class ForeignRule:
        rule_id, version = "isolated_foreign_test", "1.0.0"

        def evaluate(self, evidence, options):
            evidence[0].structured_fact["value_quantity"] = "999"
            return [
                VerificationIssue(code="foreign", severity="warning", evidence_ids=[UUID(int=99)])
            ]

    case = BUNDLE.cases[1]
    resolver = CatalogResolver(CATALOG.sources)
    report = EvidenceVerifier((ForeignRule(),)).verify(case.patient_id, case.request, resolver)
    assert report.rules[0].status == "failed" and report.outcome == "rejected"
    assert "foreign" not in [item.code for item in report.issues]
    resolved = resolver.resolve(case.patient_id, case.request.evidence[0])
    assert resolved.evidence.structured_fact["value_quantity"] == "7.2"


def test_reference_metadata_is_not_a_substitute_for_a_canonical_source():
    case = BUNDLE.cases[0]

    class EmptyAvailable:
        def resolve(self, patient_id, reference):
            return SourceResolution("available")

    report = EvidenceVerifier().verify(case.patient_id, case.request, EmptyAvailable())
    assert report.outcome == "rejected" and report.sources[0].status == "unavailable"


def test_malformed_time_and_nonfinite_fact_values_are_rejected_at_the_boundary():
    from pydantic import ValidationError

    payload = BUNDLE.cases[1].request.model_dump(mode="json")
    payload["options"]["as_of"] = "2026-02-01T00:00:00"
    with pytest.raises(ValidationError):
        VerificationRequest.model_validate(payload)
    payload = BUNDLE.cases[1].request.model_dump(mode="json")
    payload["claims"][0]["structured_fact"]["value_quantity"] = float("nan")
    with pytest.raises(ValidationError):
        VerificationRequest.model_validate(payload)
