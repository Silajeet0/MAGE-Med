"""Independent mixed-source checks. Source correspondence never certifies clinical truth."""

from datetime import datetime
from uuid import UUID, uuid5

from mage_med_contracts.reference_evidence import ReferenceEvidence, ReferenceRetrievalResponse
from mage_med_contracts.reference_workflow import (
    ReferenceAnalysis,
    ReferenceClaimCheck,
    ReferenceVerificationReport,
)
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import VerificationOptions
from mage_med_generation.provider import canonical
from mage_med_ingestion.reference_corpus import CorpusError
from mage_med_ingestion.text_structure import TextSpan, sentence_spans
from mage_med_verification.rules import OpposedNotePolarityRule, SameMeasurementRule
from neo4j.exceptions import DriverError, Neo4jError

from mage_med_backend.auth import secured_service
from mage_med_backend.generation.service import quote_options
from mage_med_backend.reference.retrieval import ReferenceRetrievalService
from mage_med_backend.retrieval.store import RetrievalStore

NAMESPACE = UUID("820819d1-f62a-4f79-8832-10659ea9473f")


def reference_quotes(item: ReferenceEvidence) -> list[str]:
    text = item.excerpt
    return list(
        dict.fromkeys(text[s.start : s.end] for s in sentence_spans(text, TextSpan(0, len(text))))
    )[:4] or [text]


@secured_service
class ReferenceVerifier:
    def __init__(self, references: ReferenceRetrievalService, sources: RetrievalStore) -> None:
        self.references, self.sources = references, sources
        self.engine = sources.engine

    def verify(
        self,
        patient_id: UUID,
        patient_evidence: list[RetrievedEvidence],
        response: ReferenceRetrievalResponse,
        analysis: ReferenceAnalysis | None,
        *,
        as_of: datetime,
    ) -> ReferenceVerificationReport:
        self.references.authorize(response)
        self.references.authorize(response.request)
        snapshot = self.sources.snapshot(patient_id)
        source_checks: dict[str, str] = {}
        options: dict[str, list[str]] = {}
        errors = []
        if (response.corpus_id, response.corpus_version) != (
            response.request.corpus_id,
            response.request.corpus_version,
        ):
            errors.append("reference_response_scope_mismatch")
        derived = {"retrieval_methods", "retrieval_score", "contributions", "graph_relationships"}
        for item in patient_evidence:
            citation = "pat:" + str(item.evidence_id)
            original = snapshot.evidence.get(item.evidence_id)
            good = (
                item.patient_id == patient_id
                and original is not None
                and canonical(item.model_dump(mode="json", exclude=derived))
                == canonical(original.model_dump(mode="json", exclude=derived))
                and (item.timestamp is None or boundary(item.timestamp) <= as_of)
            )
            source_checks[citation] = "available" if good else "wrong_patient_or_stale_source"
            if good:
                options[citation] = quote_options(item)
            else:
                errors.append("patient_scope_or_source_mismatch")
        try:
            corpus = self.references.corpus.load(response.corpus_id, response.corpus_version)
            expected = self.references._canonical(corpus, response.retrieved_at)
            graph_paths = (
                self.references._paths(
                    corpus, response.matched_concept_ids, response.request.graph_limit
                )
                if any(r.graph_paths for r in response.results)
                else {}
            )
            for reference_item in response.results:
                reference_original = expected.get(reference_item.chunk_id)
                excluded = {"retrieved_at", "contributions", "ranking_score", "graph_paths"}
                good = reference_original is not None and canonical(
                    reference_original.model_dump(mode="json", exclude=excluded)
                ) == canonical(reference_item.model_dump(mode="json", exclude=excluded))
                valid_paths = {
                    canonical(p.model_dump(mode="json"))
                    for p in graph_paths.get(reference_item.chunk_id, [])
                }
                if any(
                    canonical(p.model_dump(mode="json")) not in valid_paths
                    for p in reference_item.graph_paths
                ):
                    good = False
                source_checks[reference_item.evidence_id] = (
                    "available" if good else "reference_identity_version_hash_or_span_mismatch"
                )
                if good:
                    options[reference_item.evidence_id] = reference_quotes(reference_item)
                else:
                    errors.append("reference_source_mismatch")
        except (CorpusError, ValueError, RuntimeError, Neo4jError, DriverError):
            errors.append("reference_source_unavailable_or_stale")
            for reference_item in response.results:
                source_checks[reference_item.evidence_id] = "unavailable"
        if not response.results:
            errors.append("missing_reference_evidence")
        findings = []
        seen: dict[str, str] = {}
        if analysis is not None:
            groups = ("patient_summary", "relevant_observations", "external_evidence")
            for group in groups:
                for i, claim in enumerate(getattr(analysis, group)):
                    identifier = f"{group}:{i}"
                    required = "ref:" if group == "external_evidence" else "pat:"
                    issues = []
                    matched = (
                        claim.citation_id.startswith(required)
                        and claim.citation_id in options
                        and claim.quote in options[claim.citation_id]
                    )
                    if not matched:
                        issues.append("missing_invalid_or_wrong_type_citation_or_excerpt")
                        errors.extend(issues)
                    duplicate = " ".join(claim.quote.casefold().split())
                    if duplicate in seen:
                        issues.append("duplicate_claim:" + seen[duplicate])
                    seen[duplicate] = identifier
                    findings.append(
                        ReferenceClaimCheck(
                            claim_id=identifier,
                            citation_ids=[claim.citation_id],
                            status="NEEDS_HUMAN_REVIEW" if matched else "UNSUPPORTED",
                            source_correspondence="matched" if matched else "not_matched",
                            issue_codes=issues,
                        )
                    )
            for i, claim in enumerate(analysis.candidate_explanations):
                ids = [claim.patient_citation_id, claim.reference_citation_id]
                valid = all(k in options for k in ids)
                if not valid:
                    errors.append("unsupported_applicability_citation")
                findings.append(
                    ReferenceClaimCheck(
                        claim_id=f"applicability:{i}",
                        citation_ids=ids,
                        status="INDETERMINATE" if valid else "UNSUPPORTED",
                        source_correspondence="not_determined",
                        issue_codes=["clinical_applicability_requires_human_review"],
                    )
                )
            conflict_groups = [
                {"pat:" + str(e) for e in issue.evidence_ids}
                for rule in (SameMeasurementRule(), OpposedNotePolarityRule())
                for issue in rule.evaluate(patient_evidence, VerificationOptions(as_of=as_of))
            ]
            for i, claim in enumerate(analysis.contradictory_evidence):
                ids = [claim.first.citation_id, claim.second.citation_id]
                valid = ids[0] != ids[1] and all(
                    c.citation_id in options and c.quote in options[c.citation_id]
                    for c in (claim.first, claim.second)
                )
                if not valid:
                    errors.append("unsupported_conflict_citations")
                findings.append(
                    ReferenceClaimCheck(
                        claim_id=f"conflict:{i}",
                        citation_ids=ids,
                        status="CONTRADICTORY"
                        if valid and any(set(ids) <= group for group in conflict_groups)
                        else "INDETERMINATE"
                        if valid
                        else "UNSUPPORTED",
                        source_correspondence="matched" if valid else "not_matched",
                        issue_codes=["potential_conflict_requires_review"],
                    )
                )
        payload = {
            "sources": source_checks,
            "claims": [f.model_dump(mode="json") for f in findings],
            "errors": sorted(set(errors)),
        }
        return ReferenceVerificationReport(
            report_id=uuid5(NAMESPACE, canonical(payload).decode()),
            reference_integrity="failed" if errors else "passed",
            outcome="rejected" if errors else "requires_human_review",
            source_checks=source_checks,
            claims=findings,
            warnings=[
                *sorted(set(errors)),
                "Exact source correspondence does not establish clinical entailment.",
                "Reference publication/version dates are separate from patient event time; "
                "no universal freshness rule applied.",
                "Reference applicability and all interpretations require human review.",
            ],
        )
