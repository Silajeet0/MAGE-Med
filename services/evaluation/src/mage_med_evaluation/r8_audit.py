"""Read-only historical audit. Old scores and raw files are never rewritten."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from uuid import UUID

from mage_med_backend.generation.service import quote_options
from mage_med_backend.retrieval.store import RetrievalStore
from mage_med_contracts.verification import VerificationOptions
from sqlalchemy import create_engine

from mage_med_evaluation.fixtures import load_benchmark
from mage_med_evaluation.research_models import ResearchAnswer
from mage_med_evaluation.scoring import score_answer


def historical_audit(root: Path) -> dict[str, object]:
    directory = root / "var/evaluation/research-live-final"
    if not (directory / "observations.json").is_file():
        return {"status": "blocked", "reason": "historical_raw_study_unavailable"}
    rows = json.loads((directory / "observations.json").read_bytes())
    engine = create_engine(
        "sqlite:///file:"
        + (directory / "evaluation.sqlite").resolve().as_posix()
        + "?mode=ro&uri=true"
    )
    patient = UUID("ab4420ba-b859-5f05-8f5e-3607684b9e9d")
    catalog = list(RetrievalStore(engine).snapshot(patient).evidence.values())
    by_id = {e.evidence_id: e for e in catalog}
    _, cases = load_benchmark(root / "data/synthetic/research_evaluation/v1", root)
    by_case = {c.case_id: c for c in cases}
    totals: Counter[str] = Counter()
    details = []
    try:
        for path in sorted((directory / "private").glob("*.json")):
            receipt = json.loads(path.read_bytes())
            answer = ResearchAnswer.model_validate(receipt["answer"])
            match = next(
                r
                for r in rows
                if r["experiment"] == 1
                and f"{r['case_id']}-{r['arm']}-{r['repeat']}.json" == path.name
            )
            case = by_case[match["case_id"]]
            selected_ids = {UUID(k) for k in receipt["selected_ids"]}
            selected = [by_id[k] for k in selected_ids]
            scores, counts = score_answer(
                answer,
                selected,
                catalog,
                patient,
                VerificationOptions(
                    as_of=case.as_of,
                    window_start=case.date_from,
                    window_end=case.as_of,
                    coverage="partial",
                ),
            )
            reproduced = all(
                scores[k] == match["metrics"][k]
                for k in ("groundedness", "citation_correctness", "unsupported_claim_rate")
            )
            totals["saved_schema_valid_drafts"] += 1
            totals["reproduced_draft_scores"] += reproduced
            totals["claims"] += len(answer.claims)
            totals["inconsistent_abstentions"] += answer.abstain and bool(answer.claims)
            totals["strict_supported_claims"] += counts["exactly_supported_claims"]
            for claim in answer.claims:
                totals["citations"] += len(claim.citations)
                for key in claim.citations:
                    totals["citation_not_in_catalog"] += key not in by_id
                    totals["citation_not_in_supplied_context"] += key not in selected_ids
                    if key in by_id:
                        quotes = quote_options(by_id[key])
                        totals["valid_id_but_not_whole_excerpt"] += claim.text not in quotes
                        totals["verbatim_subspan_diagnostic"] += bool(
                            claim.text in "\n".join(quotes) and claim.text not in quotes
                        )
            details.append(
                {
                    "case_id": match["case_id"],
                    "arm": match["arm"],
                    "receipt_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "reproduced": reproduced,
                    "counts": counts,
                }
            )
    finally:
        engine.dispose()
    return {
        "status": "run",
        "metric_version": "historical-strict-correspondence-1.0.0",
        "status_counts": dict(Counter(r["status"] for r in rows)),
        "counts": dict(totals),
        "failed_generations": [
            {"case_id": r["case_id"], "arm": r["arm"], "reason": r["reason"]}
            for r in rows
            if r["status"] == "failed"
        ],
        "details": details,
        "interpretation": [
            (
                "Original post-hoc scores recomputed on saved schema-valid "
                "drafts, original selected IDs and canonical historical SQLite; "
                "no scorer or prompt edited."
            ),
            (
                "UUID schema validity is distinct from source identity: "
                "syntactically valid invented IDs pass JSON schema but fail "
                "canonical citation checks."
            ),
            (
                "Exact whole-excerpt matching intentionally rejects paraphrases "
                "and shorter snippets. These deficits do not independently prove "
                "all medical statements false."
            ),
            (
                "Failed generations stay in attempted denominators and have "
                "undefined claim metrics; raw invalid provider bodies were not "
                "retained by the historical adapter and cannot be reconstructed."
            ),
            (
                "Raw research drafts were schema-constrained but not "
                "source-filtered. Governed production packets use additional "
                "canonical verification and still require clinical review."
            ),
        ],
    }


def preservation_snapshot(root: Path, exclude: Path) -> dict[str, str]:
    files = {}
    for directory in (
        root / "var/evaluation",
        root / "data/synthetic/research_evaluation/v1",
        root / "data/synthetic/evidence_verification/v1",
    ):
        for path in sorted(directory.rglob("*")):
            if (
                path.is_file()
                and not path.resolve().is_relative_to(exclude.resolve())
                and "__pycache__" not in path.parts
            ):
                with path.open("rb") as stream:
                    files[path.relative_to(root).as_posix()] = hashlib.file_digest(
                        stream, "sha256"
                    ).hexdigest()
    return files
