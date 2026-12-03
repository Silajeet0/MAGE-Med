"""Same post-hoc deterministic scorer for all generation arms, including abstentions."""

import json
from collections.abc import Iterable
from uuid import UUID

from mage_med_backend.generation.service import quote_options
from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationClaim,
    VerificationOptions,
    VerificationRequest,
)
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver

from mage_med_evaluation.metrics import ratio
from mage_med_evaluation.research_models import ResearchAnswer


def score_answer(
    answer: ResearchAnswer,
    selected: list[RetrievedEvidence],
    catalog: list[RetrievedEvidence],
    patient: UUID,
    options: VerificationOptions,
) -> tuple[dict[str, float | None], dict[str, int]]:
    claims = []
    selected_ids = {e.evidence_id for e in selected}
    by_id = {e.evidence_id: e for e in catalog}
    for index, item in enumerate(answer.claims):
        fact = None
        if any(
            by_id.get(key) is not None and by_id[key].structured_fact is not None
            for key in item.citations
        ):
            try:
                value = json.loads(item.text)
                if isinstance(value, dict) and value:
                    fact = value
            except ValueError:
                pass
        claims.append(
            VerificationClaim(
                claim_id=f"generated:{index}",
                kind="structured_fact" if fact else "source_quote",
                text=item.text,
                structured_fact=fact,
                citations=item.citations,
                patient_id=patient,
            )
        )
    report = EvidenceVerifier().verify(
        patient,
        VerificationRequest(
            options=options,
            evidence=[EvidenceReference.from_evidence(e) for e in selected],
            claims=claims,
        ),
        CatalogResolver(catalog),
    )

    def excerpt_match(claim: VerificationClaim, key: UUID) -> bool:
        return key in by_id and (
            claim.structured_fact is not None or claim.text in quote_options(by_id[key])
        )

    matched = sum(
        c.source_correspondence == "matched"
        and c.reference_integrity == "passed"
        and any(excerpt_match(claims[index], key) for key in claims[index].citations)
        for index, c in enumerate(report.claims)
    )
    citation_total = sum(len(c.citations) for c in answer.claims)
    # Validate each link separately: one good link cannot launder another bad link.
    correct = 0
    for claim in claims:
        for key in claim.citations:
            if key not in selected_ids or key not in by_id or not excerpt_match(claim, key):
                continue
            single = claim.model_copy(update={"citations": [key]})
            check = EvidenceVerifier().verify(
                patient,
                VerificationRequest(
                    options=options,
                    evidence=[EvidenceReference.from_evidence(by_id[key])],
                    claims=[single],
                ),
                CatalogResolver(catalog),
            )
            correct += int(
                check.claims[0].reference_integrity == "passed"
                and check.claims[0].source_correspondence == "matched"
            )
    counts = {
        "asserted_claims": len(claims),
        "exactly_supported_claims": matched,
        "not_exactly_supported_claims": len(claims) - matched,
        "citations": citation_total,
        "correct_citations": correct,
        "uncited_claims": sum(not c.citations for c in claims),
    }
    metrics = {
        "groundedness": ratio(matched, len(claims)),
        "unsupported_claim_rate": ratio(len(claims) - matched, len(claims)),
        "citation_correctness": ratio(correct, citation_total),
        "abstention_rate": float(answer.abstain),
        "empty_response_rate": float(not claims),
        "inconsistent_abstention_rate": float(answer.abstain and bool(claims)),
    }
    return metrics, counts


def confusion(
    expected: Iterable[str], actual: Iterable[str]
) -> tuple[dict[str, float | None], dict[str, int]]:
    truth, found = set(expected), set(actual)
    tp, fp, fn = len(truth & found), len(found - truth), len(truth - found)
    return {
        "contradiction_recall": ratio(tp, tp + fn),
        "contradiction_precision": ratio(tp, tp + fp),
    }, {"contradiction_tp": tp, "contradiction_fp": fp, "contradiction_fn": fn}
