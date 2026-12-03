"""Offline candidate release ablation; production verification is never disabled."""

from pathlib import Path
from time import perf_counter

from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver, digest

from mage_med_evaluation.metrics import ratio
from mage_med_evaluation.research_models import Observation
from mage_med_evaluation.runner import load_suite
from mage_med_evaluation.scoring import confusion


def verification_ablation(root: Path, repeat: int) -> list[Observation]:
    _, catalog, cases = load_suite(root)
    resolver = CatalogResolver(catalog.sources)
    rows = []
    for case in cases.cases:
        for enabled in (False, True):
            started = perf_counter()
            if enabled:
                gate = EvidenceVerifier().verify(case.patient_id, case.request, resolver)
                released = {
                    c.claim_id
                    for c in gate.claims
                    if c.reference_integrity == "passed" and c.source_correspondence == "matched"
                }
                warnings = {i.code for i in gate.issues if i.code.startswith("potential_")}
            else:
                released = {c.claim_id for c in case.request.claims}
                warnings = set()
            elapsed = (perf_counter() - started) * 1000
            # Measurement happens after the arm's release decision and is not in its latency.
            audit = EvidenceVerifier().verify(case.patient_id, case.request, resolver)
            selected = [c for c in audit.claims if c.claim_id in released]
            unsupported = sum(
                c.source_correspondence != "matched" or c.reference_integrity != "passed"
                for c in selected
            )
            incorrect = sum(c.reference_integrity != "passed" for c in selected)
            metrics, counts = confusion(
                [c for c in case.expected.warning_codes if c.startswith("potential_")], warnings
            )
            metrics.update(
                unsupported_statement_rate=ratio(unsupported, len(selected)),
                incorrect_reference_rate=ratio(incorrect, len(selected)),
                release_rate=ratio(len(selected), len(case.request.claims)),
                latency_ms=elapsed,
            )
            counts.update(
                released_statements=len(selected),
                unsupported_statements=unsupported,
                incorrect_references=incorrect,
            )
            rows.append(
                Observation(
                    experiment=3,
                    arm="with_verification" if enabled else "without_verification",
                    case_id=case.case_id,
                    repeat=repeat,
                    status="run",
                    metrics=metrics,
                    counts=counts,
                    execution_sha256=digest(audit.model_dump(mode="json")),
                )
            )
    return rows
