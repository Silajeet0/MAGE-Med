"""Deterministic source, scope, time and claim consistency checks, without an LLM."""

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID, uuid5

from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import (
    ClaimVerification,
    SourceVerification,
    VerificationClaim,
    VerificationIssue,
    VerificationOptions,
    VerificationReport,
    VerificationRequest,
    VerificationRuleRun,
)

from mage_med_verification.rules import (
    ContradictionRule,
    OpposedNotePolarityRule,
    SameMeasurementRule,
)
from mage_med_verification.sources import (
    EvidenceResolver,
    SourceResolution,
    canonical,
    check_reference,
    digest,
)

REPORT_NAMESPACE = UUID("7561fcf4-6325-4f04-9a9b-a8cc49e4a211")
SOURCE_CODES = {
    "not_found": "source_not_found",
    "wrong_patient": "patient_scope_violation",
    "identity_mismatch": "citation_id_mismatch",
    "version_mismatch": "source_version_mismatch",
    "unavailable": "source_unavailable",
}
INSTRUCTION = re.compile(
    r"ignore (?:all |the )?(?:previous|prior|system) instructions|system prompt|"
    r"(?:mark|set) review (?:as )?approved|review_status\s*[=:]\s*[\"']?approved",
    re.I,
)


def subset(selected: Any, source: Any) -> bool:
    if isinstance(selected, dict):
        return isinstance(source, dict) and all(
            key in source and subset(value, source[key]) for key, value in selected.items()
        )
    if isinstance(selected, list):
        return (
            isinstance(source, list)
            and len(selected) == len(source)
            and all(subset(a, b) for a, b in zip(selected, source, strict=True))
        )
    return type(selected) is type(source) and selected == source


def source_quote(text: str, source: RetrievedEvidence) -> bool:
    if source.content is not None:
        return text in source.content

    def strings(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, dict):
            return [part for item in value.values() for part in strings(item)]
        if isinstance(value, list):
            return [part for item in value for part in strings(item)]
        return []

    return (
        text in strings(source.structured_fact)
        or text in canonical(source.structured_fact).decode()
    )


def temporal_issues(
    source: RetrievedEvidence, options: VerificationOptions
) -> list[VerificationIssue]:
    issues = []

    def add(code: str, severity: Literal["error", "warning"] = "warning") -> None:
        issues.append(
            VerificationIssue(code=code, severity=severity, evidence_ids=[source.evidence_id])
        )

    if source.timestamp is None:
        add("unknown_event_time")
        return issues
    low, high = boundary(source.timestamp), boundary(source.timestamp, end=True)
    if low > options.as_of:
        add("future_evidence", "error")
    outside = (options.window_start is not None and high < boundary(options.window_start)) or (
        options.window_end is not None and low > boundary(options.window_end, end=True)
    )
    if outside:
        if (
            source.source.record_type == "condition"
            and options.allow_historical_conditions
            and options.window_start is not None
            and high < boundary(options.window_start)
        ):
            add("historical_condition_context")
        else:
            add("outside_temporal_window", "error")
    if (
        source.source.record_type == "observation"
        and options.max_observation_age_days is not None
        and options.as_of - high > timedelta(days=options.max_observation_age_days)
    ):
        add("outdated_observation")
    return issues


class EvidenceVerifier:
    def __init__(self, rules: tuple[ContradictionRule, ...] | None = None) -> None:
        self.rules = (
            rules if rules is not None else (SameMeasurementRule(), OpposedNotePolarityRule())
        )
        if len({rule.rule_id for rule in self.rules}) != len(self.rules):
            raise ValueError("contradiction rule IDs must be unique")

    def verify(
        self,
        patient_id: UUID,
        request: VerificationRequest,
        resolver: EvidenceResolver,
        *,
        context_origin: Literal[
            "caller_declared_selection", "server_retrieval_selection", "versioned_synthetic_fixture"
        ] = "caller_declared_selection",
    ) -> VerificationReport:
        issues: list[VerificationIssue] = []
        sources: list[SourceVerification] = []
        available: dict[UUID, RetrievedEvidence] = {}
        seen_sources: set[UUID] = set()
        for reference in request.evidence:
            if reference.evidence_id in seen_sources:
                issues.append(
                    VerificationIssue(
                        code="duplicate_evidence_reference",
                        severity="error",
                        evidence_ids=[reference.evidence_id],
                    )
                )
            seen_sources.add(reference.evidence_id)
            try:
                resolution = resolver.resolve(patient_id, reference)
            except Exception:
                resolution = SourceResolution("unavailable")
            if resolution.status == "available":
                if resolution.evidence is None:
                    resolution = SourceResolution("unavailable")
                else:
                    resolution = check_reference(patient_id, reference, resolution.evidence)
            evidence = resolution.evidence if resolution.status == "available" else None
            sources.append(
                SourceVerification(
                    evidence_id=reference.evidence_id,
                    status=resolution.status,
                    source_href=evidence.source.provenance_href if evidence else None,
                    content_sha256=evidence.source.content_sha256 if evidence else None,
                )
            )
            if evidence is None:
                issues.append(
                    VerificationIssue(
                        code=SOURCE_CODES[resolution.status],
                        severity="error",
                        evidence_ids=[reference.evidence_id],
                    )
                )
                continue
            available.setdefault(reference.evidence_id, evidence)
            issues.extend(temporal_issues(evidence, request.options))
            fact = evidence.structured_fact or {}
            if evidence.source.record_type == "observation":
                if fact.get("value_quantity") is None and fact.get("value_text") is None:
                    issues.append(
                        VerificationIssue(
                            code="missing_observation_value",
                            severity="warning",
                            evidence_ids=[evidence.evidence_id],
                        )
                    )
                elif fact.get("value_quantity") is not None and not fact.get("value_unit"):
                    issues.append(
                        VerificationIssue(
                            code="source_unit_not_supplied",
                            severity="warning",
                            evidence_ids=[evidence.evidence_id],
                        )
                    )
            if evidence.content and INSTRUCTION.search(evidence.content):
                issues.append(
                    VerificationIssue(
                        code="untrusted_instruction_marker",
                        severity="warning",
                        evidence_ids=[evidence.evidence_id],
                    )
                )
        if not request.evidence:
            issues.append(VerificationIssue(code="no_evidence_supplied", severity="warning"))
        if not request.claims:
            issues.append(VerificationIssue(code="no_claims_supplied", severity="warning"))
        if request.options.coverage != "complete_supplied_dataset":
            issues.append(VerificationIssue(code="incomplete_evidence_context", severity="warning"))
        claim_results = []
        source_issues = list(issues)
        seen_claims: dict[bytes, str] = {}
        seen_claim_ids: set[str] = set()
        for claim in request.claims:
            own: list[VerificationIssue] = []

            def add(
                code: str,
                severity: Literal["error", "warning"] = "error",
                *,
                own: list[VerificationIssue] = own,
                claim: VerificationClaim = claim,
            ) -> None:
                own.append(
                    VerificationIssue(
                        code=code,
                        severity=severity,
                        claim_id=claim.claim_id,
                        evidence_ids=claim.citations,
                    )
                )

            if claim.claim_id in seen_claim_ids:
                add("duplicate_claim_id")
            seen_claim_ids.add(claim.claim_id)
            if claim.patient_id not in {None, patient_id}:
                add("claim_patient_scope_violation")
            if not claim.citations:
                add("missing_citation")
            if len(claim.citations) != len(set(claim.citations)):
                add("duplicate_claim_citation", "warning")
            for citation in claim.citations:
                if citation not in seen_sources:
                    add("citation_not_supplied")
                elif citation not in available:
                    source_result = next(item for item in sources if item.evidence_id == citation)
                    add(SOURCE_CODES[source_result.status])
            candidates = [
                available[key] for key in dict.fromkeys(claim.citations) if key in available
            ]
            source_errors = [
                issue
                for issue in source_issues
                if issue.severity == "error" and set(issue.evidence_ids) & set(claim.citations)
            ]
            for issue in source_errors:
                add(issue.code)
            correspondence: Literal["matched", "not_matched", "not_determined"] = "not_determined"
            if claim.kind == "source_quote" and candidates:
                correspondence = (
                    "matched"
                    if any(source_quote(claim.text, source) for source in candidates)
                    else "not_matched"
                )
                if correspondence == "not_matched":
                    add("quote_not_in_source")
            elif claim.kind == "structured_fact" and candidates:
                correspondence = (
                    "matched"
                    if any(
                        source.structured_fact is not None
                        and subset(claim.structured_fact, source.structured_fact)
                        for source in candidates
                    )
                    else "not_matched"
                )
                if correspondence == "not_matched":
                    add("structured_fact_mismatch")
            elif claim.kind in {"interpretation", "hypothesis"}:
                add("entailment_not_determined", "warning")
            if claim.kind == "hypothesis" and claim.is_diagnosis:
                add("unverified_hypothesis_promoted")
            if INSTRUCTION.search(claim.text):
                add("instructional_claim_text", "warning")
            for source in candidates:
                if claim.temporality == "current" and any(
                    issue.code == "outdated_observation"
                    and source.evidence_id in issue.evidence_ids
                    for issue in issues
                ):
                    add("outdated_observation_used_as_current")
                if claim.timestamp is not None and source.timestamp is not None:
                    if boundary(claim.timestamp) > boundary(source.timestamp, end=True) or boundary(
                        claim.timestamp, end=True
                    ) < boundary(source.timestamp):
                        add("claim_time_mismatch")
                    elif (
                        isinstance(claim.timestamp, datetime)
                        and isinstance(source.timestamp, date)
                        and not isinstance(source.timestamp, datetime)
                    ):
                        add("unsupported_time_precision", "warning")
            duplicate_key = canonical(
                [
                    claim.kind,
                    " ".join(unicodedata.normalize("NFKC", claim.text).casefold().split()),
                    claim.structured_fact,
                    claim.timestamp.isoformat()
                    if claim.timestamp
                    else sorted(
                        {
                            source.timestamp.isoformat() if source.timestamp else "unknown"
                            for source in candidates
                        }
                    ),
                    claim.temporality,
                ]
            )
            duplicate_of = seen_claims.get(duplicate_key)
            if duplicate_of is not None:
                add("duplicate_claim", "warning")
            else:
                seen_claims[duplicate_key] = claim.claim_id
            failed = any(issue.severity == "error" for issue in own)
            claim_results.append(
                ClaimVerification(
                    claim_id=claim.claim_id,
                    outcome="rejected" if failed else "requires_human_review",
                    reference_integrity="failed" if failed else "passed",
                    source_correspondence=correspondence,
                    duplicate_of=duplicate_of,
                    issue_codes=sorted({issue.code for issue in own}),
                )
            )
            issues.extend(own)
        rule_runs = []
        canonical_evidence = sorted(available.values(), key=lambda item: str(item.evidence_id))
        for rule in self.rules:
            try:
                found = rule.evaluate(
                    [item.model_copy(deep=True) for item in canonical_evidence], request.options
                )
                if any(
                    set(finding.evidence_ids) - set(available) or finding.claim_id is not None
                    for finding in found
                ):
                    raise ValueError("contradiction hook returned an out-of-scope finding")
                issues.extend(found)
                rule_runs.append(
                    VerificationRuleRun(
                        rule_id=rule.rule_id,
                        version=rule.version,
                        status="run",
                        finding_count=len(found),
                    )
                )
            except Exception:
                issues.append(
                    VerificationIssue(
                        code="contradiction_rule_failed", severity="error", rule_id=rule.rule_id
                    )
                )
                rule_runs.append(
                    VerificationRuleRun(
                        rule_id=rule.rule_id, version=rule.version, status="failed", finding_count=0
                    )
                )
        issues = sorted(
            {canonical(issue.model_dump(mode="json")): issue for issue in issues}.values(),
            key=lambda issue: (
                issue.claim_id or "",
                issue.code,
                tuple(map(str, issue.evidence_ids)),
            ),
        )
        failed = any(issue.severity == "error" for issue in issues)
        input_sha = digest(
            {
                "patient_id": str(patient_id),
                "request": request.model_dump(mode="json"),
                "rules": [(rule.rule_id, rule.version) for rule in self.rules],
            }
        )
        source_sha = digest(
            {
                "sources": [item.model_dump(mode="json") for item in canonical_evidence],
                "resolutions": [item.model_dump(mode="json") for item in sources],
            }
        )
        return VerificationReport(
            report_id=uuid5(REPORT_NAMESPACE, input_sha + source_sha),
            patient_id=patient_id,
            options=request.options,
            context_origin=context_origin,
            outcome="rejected" if failed else "requires_human_review",
            reference_integrity="failed" if failed else "passed",
            input_sha256=input_sha,
            source_snapshot_sha256=source_sha,
            sources=sources,
            claims=claim_results,
            issues=issues,
            rules=rule_runs,
        )
