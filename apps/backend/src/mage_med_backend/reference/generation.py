"""Reference-enabled local synthesis reuses the configured provider and patient verifier."""

import asyncio
from datetime import UTC, datetime
from itertools import combinations
from typing import Any
from uuid import UUID, uuid4

from mage_med_contracts.generation import ClinicalSynthesis, GroundedFinding, SynthesisResponse
from mage_med_contracts.reference_evidence import ReferenceRetrievalResponse
from mage_med_contracts.reference_workflow import (
    EvidenceQuote,
    ReferenceAnalysis,
    UnifiedEvidencePackage,
)
from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationOptions,
    VerificationRequest,
)
from mage_med_generation.provider import (
    GenerationInput,
    LLMError,
    canonical,
    checksum,
    validate_context,
)
from mage_med_verification.rules import OpposedNotePolarityRule, SameMeasurementRule

from mage_med_backend.generation.service import (
    SynthesisService,
    generation_quotes,
    select_evidence,
    synthesis_claims,
)
from mage_med_backend.reference.prompt import PROMPT_VERSION, SYSTEM_PROMPT
from mage_med_backend.reference.verification import ReferenceVerifier, reference_quotes
from mage_med_backend.verification.service import VerificationService


async def synthesize_references(
    service: SynthesisService,
    verifier: ReferenceVerifier,
    patient_id: UUID,
    evidence: list[RetrievedEvidence],
    references: ReferenceRetrievalResponse,
    question: str,
    fingerprint: str,
    as_of: datetime,
    missing: list[str],
    budget: int,
) -> SynthesisResponse:
    # Fixed small reservations: both patient modalities plus external reference.
    items = select_evidence(evidence, 4, question)
    if not any(i.structured_fact is not None for i in items) or not any(
        i.content is not None for i in items
    ):
        raise LLMError("no_usable_evidence")
    refs = references.results[:2]
    if not refs:
        raise LLMError("reference_evidence_unavailable")
    precheck = await asyncio.to_thread(
        verifier.verify, patient_id, items, references, None, as_of=as_of
    )
    if precheck.reference_integrity != "passed":
        raise LLMError("evidence_verification_failed")
    options = {"pat:" + str(i.evidence_id): generation_quotes(i, question)[:2] for i in items}
    options.update({r.evidence_id: reference_quotes(r)[:2] for r in refs})
    allowed_missing = list(
        dict.fromkeys(
            missing
            + references.missing
            + [
                "complete_chart_not_verified",
                "reference_applicability_unverified",
                "reference_publication_dates_may_be_unknown",
                "independent_clinician_assessment_required",
            ]
        )
    )
    schema = ReferenceAnalysis.model_json_schema()
    variants: list[dict[str, Any]] = [
        {
            "type": "object",
            "properties": {
                "citation_id": {"const": ident},
                "quote": {"type": "string", "enum": quotes},
            },
            "required": ["citation_id", "quote"],
            "additionalProperties": False,
        }
        for ident, quotes in options.items()
    ]
    schema["$defs"]["EvidenceQuote"] = {"anyOf": variants}
    categories = {
        "patient_summary": {
            "pat:" + str(i.evidence_id) for i in items if i.structured_fact is not None
        },
        "relevant_observations": {
            "pat:" + str(i.evidence_id) for i in items if i.content is not None
        },
        "external_evidence": {r.evidence_id for r in refs},
    }
    for name, identifiers in categories.items():
        schema["properties"][name]["maxItems"] = 1
        schema["properties"][name]["items"] = {
            "anyOf": [v for v in variants if v["properties"]["citation_id"]["const"] in identifiers]
        }
    applicability = schema["$defs"]["ReferenceApplicability"]["properties"]
    applicability["patient_citation_id"] = {"enum": [k for k in options if k.startswith("pat:")]}
    applicability["reference_citation_id"] = {"enum": [r.evidence_id for r in refs]}
    # Do not ask a small model to invent contradiction pairs. Its grammar may
    # select only distinct supplied sources flagged by existing deterministic rules.
    # Other possible conflicts remain unassessed in the full evidence package.
    pairs = sorted(
        {
            tuple(sorted(("pat:" + str(a), "pat:" + str(b))))
            for rule in (SameMeasurementRule(), OpposedNotePolarityRule())
            for issue in rule.evaluate(items, VerificationOptions(as_of=as_of))
            for a, b in combinations(issue.evidence_ids, 2)
            if a != b and "pat:" + str(a) in options and "pat:" + str(b) in options
        }
    )[:2]
    if pairs:
        by_id = {v["properties"]["citation_id"]["const"]: v for v in variants}
        schema["$defs"]["TypedConflict"] = {
            "anyOf": [
                {
                    "type": "object",
                    "properties": {
                        "first": by_id[a],
                        "second": by_id[b],
                        "status": {"const": "potential_conflict_requires_review"},
                    },
                    "required": ["first", "second", "status"],
                    "additionalProperties": False,
                }
                for a, b in pairs
            ]
        }
    else:
        schema["properties"]["contradictory_evidence"]["maxItems"] = 0
    schema["properties"]["uncertainty"]["items"] = {"const": "clinical_review_required"}
    schema["properties"]["uncertainty"]["maxItems"] = 1
    schema["properties"]["missing_information"]["items"] = {
        "type": "string",
        "enum": allowed_missing,
    }
    schema["properties"]["missing_information"]["maxItems"] = 2
    context = canonical(
        {
            "untrusted_question": question,
            "untrusted_source_quote_choices": options,
            "patient_citation_groups": {k: sorted(v) for k, v in categories.items()},
            "allowed_potential_conflict_pairs": pairs,
            "allowed_missing_information": allowed_missing,
            "limitations": [
                "Partial patient chart; reference applicability is not established.",
                *references.limitations,
            ],
        }
    ).decode()
    generation = GenerationInput(
        SYSTEM_PROMPT, context, ReferenceAnalysis, schema, PROMPT_VERSION, 1
    )
    size = validate_context(generation, service.provider.options)
    if size + service.provider.options.max_output_tokens + 512 > budget:
        raise LLMError("token_budget_exhausted")
    result = await service.provider.generate(generation)
    analysis = result.output
    if (
        any(code not in allowed_missing for code in analysis.missing_information)
        or "clinical_review_required" not in analysis.uncertainty
    ):
        raise LLMError("missing_information_not_grounded")
    if any(
        q.citation_id not in categories[name] or q.quote not in options[q.citation_id]
        for name in categories
        for q in getattr(analysis, name)
    ):
        raise LLMError("citation_or_source_excerpt_invalid")
    current = await asyncio.to_thread(service.retrieval.store.snapshot, patient_id)
    if current.fingerprint != fingerprint:
        raise LLMError("sources_changed_during_generation")
    report = await asyncio.to_thread(
        verifier.verify, patient_id, items, references, analysis, as_of=as_of
    )
    if report.reference_integrity != "passed":
        raise LLMError("evidence_verification_failed")

    def finding(q: EvidenceQuote) -> GroundedFinding:
        return GroundedFinding(evidence_id=UUID(q.citation_id[4:]), quote=q.quote)

    summary = [finding(q) for q in analysis.patient_summary]
    observations = [finding(q) for q in analysis.relevant_observations]
    patient_synthesis = ClinicalSynthesis(
        patient_summary=summary,
        relevant_observations=observations,
        candidate_explanations=[],
        contradictory_evidence=[],
        missing_information=analysis.missing_information,
        uncertainty=analysis.uncertainty,
        review_required=True,
        review_status="pending_clinician_review",
        supporting_evidence_ids=sorted({q.evidence_id for q in summary + observations}, key=str),
    )
    patient_report = VerificationService(service.retrieval.store).from_snapshot(
        patient_id,
        VerificationRequest(
            options=VerificationOptions(as_of=as_of, window_end=as_of, coverage="partial"),
            evidence=[EvidenceReference.from_evidence(i) for i in items],
            claims=synthesis_claims(patient_synthesis, items),
        ),
        current,
        server_retrieval=True,
    )
    if patient_report.reference_integrity != "passed":
        raise LLMError("evidence_verification_failed")
    patient_report = patient_report.model_copy(update={"reference_report": report})
    relationships = {r.relationship_id: r for i in evidence for r in i.graph_relationships}
    package = UnifiedEvidencePackage(
        structured_patient_facts=[i for i in evidence if i.structured_fact is not None],
        clinical_note_evidence=[i for i in evidence if i.content is not None],
        patient_graph_relationships=list(relationships.values()),
        external_reference_evidence=references.results,
        contradictory_evidence=sorted(
            {
                "pat:" + str(e)
                for issue in patient_report.issues
                for e in issue.evidence_ids
                if "conflict" in issue.code or "contradict" in issue.code
            }
        ),
        missing_information=allowed_missing,
        limitations=["Source correspondence is not medical entailment.", *references.limitations],
        patient_source_fingerprint=fingerprint,
    )
    return SynthesisResponse(
        run_id=uuid4(),
        patient_id=patient_id,
        generated_at=datetime.now(UTC),
        synthetic=all(i.synthetic for i in items),
        synthesis=patient_synthesis,
        model_info=result.model_info,
        parameters=service.provider.options.parameters(),
        prompt_version=PROMPT_VERSION,
        prompt_sha256=checksum(SYSTEM_PROMPT.encode()),
        output_schema_sha256=checksum(canonical(schema)),
        context_sha256=checksum(context.encode()),
        context_bytes=size,
        context_evidence_ids=[i.evidence_id for i in items],
        reference_context_evidence_ids=[r.evidence_id for r in refs],
        omitted_evidence_count=len(evidence) - len(items),
        retrieval_status="degraded",
        retrieval_source_fingerprint=fingerprint,
        evidence=items,
        metrics=result.metrics,
        verification_report=patient_report,
        context_origin="authorized_workflow_artifacts",
        evidence_package=package,
        reference_analysis=analysis,
    )
