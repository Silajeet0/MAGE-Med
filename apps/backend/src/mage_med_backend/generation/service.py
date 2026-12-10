"""Grounded clinical synthesis connected to the GraphRAG boundary."""

import asyncio
import json
import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from mage_med_contracts.generation import (
    ClinicalSynthesis,
    ClinicalSynthesisDraft,
    GroundedFinding,
    SynthesisRequest,
    SynthesisResponse,
    SynthesisSelection,
)
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import (
    EvidenceReference,
    VerificationClaim,
    VerificationOptions,
    VerificationRequest,
)
from mage_med_generation.provider import (
    GenerationInput,
    LLMError,
    LLMProvider,
    canonical,
    checksum,
    validate_context,
)
from mage_med_ingestion.text_structure import TextSpan, sentence_spans
from mage_med_retrieval.fusion import process_query, tokens

from mage_med_backend.auth import secured_service
from mage_med_backend.generation.prompt import PROMPT_VERSION, SYSTEM_PROMPT
from mage_med_backend.retrieval.service import RetrievalService, searchable
from mage_med_backend.verification.service import VerificationService


def quote_options(item: RetrievedEvidence) -> list[str]:
    text = searchable(item)
    if len(text) > 4096:
        raise LLMError("context_evidence_too_large")
    if item.structured_fact is not None:

        def supplied(value: Any) -> Any:
            if isinstance(value, dict):
                return {
                    key: supplied(part)
                    for key, part in value.items()
                    if part is not None and part != []
                }
            if isinstance(value, list):
                return [supplied(part) for part in value]
            return value

        # Canonical rendering of supplied structured values; retain zero/false,
        # units and ranges, while omitting null placeholders from a quotation.
        return [canonical(supplied(json.loads(text))).decode()]
    # Whole sentences retain negation and source characters; no value-only clipping.
    sentences = [
        text[span.start : span.end] for span in sentence_spans(text, TextSpan(0, len(text)))
    ]
    return list(dict.fromkeys(sentences or [text]))[:16]


QUESTION_WORDS = frozenset(
    "summarize summary recorded results history preserving dates conflicting supplied clinical "
    "evidence information please review records findings".split()
)


def generation_quotes(item: RetrievedEvidence, question: str = "") -> list[str]:
    """New generation choices only; legacy exact-source verification stays compatible."""
    quotes = quote_options(item)
    if item.content is not None:
        # Omit standalone fixture labels, never rewrite clinical sentences or negation.
        quotes = [
            quote
            for quote in quotes
            if not re.fullmatch(
                r"SYNTHETIC(?: FICTIONAL TEST DATA| NOTE [\u2014\u2013-] "
                r"(?:FICTIONAL TEST DATA, NOT CLINICIAN-AUTHORED|INTENTIONAL CONFLICT FOR TESTING|"
                r"NEGATION TEST|OUTDATED TEST DATA))[.]?",
                quote.strip(),
            )
        ]
    _, terms = process_query(question)
    wanted = set(terms) - QUESTION_WORDS
    return sorted(quotes, key=lambda quote: -len(wanted.intersection(tokens(quote))))


def select_evidence(
    evidence: list[RetrievedEvidence], maximum: int, question: str = ""
) -> list[RetrievedEvidence]:
    # Selection is bounded to already-authorized evidence. Original retrieval scores
    # remain untouched; lexical coverage is a generation-context preference only.
    _, terms = process_query(question)
    wanted = set(terms) - QUESTION_WORDS
    eligible = [item for item in evidence if generation_quotes(item, question)]
    matches = {item.evidence_id: wanted.intersection(tokens(searchable(item))) for item in eligible}
    selected: list[RetrievedEvidence] = []
    uncovered = set(wanted)
    remaining = list(eligible)
    # Reserve one useful source per available modality before filling other slots.
    for modality in sorted({item.modality for item in eligible}):
        candidates = [item for item in remaining if item.modality == modality]
        best = max(
            candidates,
            key=lambda item: (
                len(matches[item.evidence_id] & uncovered),
                len(matches[item.evidence_id]),
                item.source.record_type != "encounter",
                item.retrieval_score,
            ),
        )
        selected.append(best)
        remaining.remove(best)
        uncovered -= matches[best.evidence_id]
    while remaining and len(selected) < maximum:
        best = max(
            remaining,
            key=lambda item: (
                len(matches[item.evidence_id] & uncovered),
                len(matches[item.evidence_id]),
                item.source.record_type != "encounter",
                item.retrieval_score,
            ),
        )
        selected.append(best)
        remaining.remove(best)
        uncovered -= matches[best.evidence_id]
    return selected[:maximum]


def missing_codes(selection: SynthesisSelection, items: list[RetrievedEvidence]) -> list[str]:
    codes = [
        "complete_chart_not_verified",
        "reference_guidelines_not_supplied",
        "independent_clinician_assessment_required",
    ]
    kinds = {item.source.record_type for item in items}
    for kind in ("observation", "condition", "medication_request", "allergy"):
        if kind not in kinds:
            codes.append(f"no_{kind}_record_in_supplied_context")
    if any(item.timestamp is None for item in items):
        codes.append("clinical_times_missing_in_supplied_context")
    return list(
        dict.fromkeys(codes + ["retrieval:" + code for code in selection.missing + selection.stale])
    )


def condition_labels(items: list[RetrievedEvidence]) -> dict[UUID, str]:
    labels = {}
    for item in items:
        if item.source.record_type == "condition" and item.structured_fact:
            concept = item.structured_fact.get("code") or {}
            label = concept.get("display") or concept.get("text")
            if isinstance(label, str) and label:
                labels[item.evidence_id] = label
    return labels


def findings(synthesis: ClinicalSynthesisDraft) -> list[GroundedFinding]:
    values = [*synthesis.patient_summary, *synthesis.relevant_observations]
    for item in synthesis.candidate_explanations:
        values.extend([item.candidate, *item.basis])
    for conflict in synthesis.contradictory_evidence:
        values.extend([conflict.first, conflict.second])
    return values


def synthesis_claims(
    synthesis: ClinicalSynthesis, items: list[RetrievedEvidence], prefix: str = "synthesis"
) -> list[VerificationClaim]:
    claims = []
    by_id = {item.evidence_id: item for item in items}
    for index, finding in enumerate(findings(synthesis)):
        fact = None
        if by_id[finding.evidence_id].structured_fact is not None:
            try:
                parsed = json.loads(finding.quote)
                fact = parsed if isinstance(parsed, dict) and parsed else None
            except ValueError:
                pass
        claims.append(
            VerificationClaim(
                claim_id=f"{prefix}:{index}",
                kind="structured_fact" if fact else "source_quote",
                text=finding.quote,
                structured_fact=fact,
                citations=[finding.evidence_id],
                patient_id=by_id[finding.evidence_id].patient_id,
                timestamp=by_id[finding.evidence_id].timestamp,
            )
        )
    return claims


def verify_synthesis(
    synthesis: ClinicalSynthesis, items: list[RetrievedEvidence], allowed_missing: list[str]
) -> None:
    options = {item.evidence_id: set(quote_options(item)) for item in items}
    labels = condition_labels(items)
    for evidence_id, label in labels.items():
        options[evidence_id].add(label)
    claims = findings(synthesis)
    if any(
        claim.evidence_id not in options or claim.quote not in options[claim.evidence_id]
        for claim in claims
    ):
        raise LLMError("citation_or_source_excerpt_invalid")
    cited = {claim.evidence_id for claim in claims}
    if set(synthesis.supporting_evidence_ids) != cited or len(
        synthesis.supporting_evidence_ids
    ) != len(cited):
        raise LLMError("supporting_evidence_ids_invalid")
    if {item.modality for item in items if item.evidence_id in cited} != {
        item.modality for item in items
    }:
        raise LLMError("modality_coverage_invalid")
    for candidate in synthesis.candidate_explanations:
        if labels.get(candidate.candidate.evidence_id) != candidate.candidate.quote:
            raise LLMError("unsupported_candidate_explanation")
    if any(
        item.first.evidence_id == item.second.evidence_id
        for item in synthesis.contradictory_evidence
    ):
        raise LLMError("conflict_sources_invalid")
    if any(code not in allowed_missing for code in synthesis.missing_information):
        raise LLMError("missing_information_not_grounded")
    if "clinical_review_required" not in synthesis.uncertainty:
        raise LLMError("clinical_review_required")


@secured_service
class SynthesisService:
    def __init__(
        self, retrieval: RetrievalService, provider: LLMProvider, *, max_evidence: int = 4
    ) -> None:
        if not 2 <= max_evidence <= 12:
            raise ValueError("synthesis requires 2-12 evidence slots")
        self.retrieval = retrieval
        self.provider = provider
        self.max_evidence = max_evidence

    async def synthesize(self, patient_id: UUID, request: SynthesisRequest) -> SynthesisResponse:
        retrieval = await asyncio.to_thread(self.retrieval.retrieve, patient_id, request.retrieval)
        if retrieval.status == "unavailable":
            raise LLMError("retrieval_unavailable")
        if not retrieval.results:
            raise LLMError("no_usable_evidence")
        return await self.synthesize_selection(
            patient_id,
            SynthesisSelection(
                question=retrieval.normalized_query,
                evidence=retrieval.results,
                source_fingerprint=retrieval.source_fingerprint,
                as_of=datetime.now(UTC),
                status=retrieval.status,
                context_origin="server_retrieval",
                missing=retrieval.missing,
                stale=retrieval.stale,
                window_start=request.retrieval.date_from,
                window_end=request.retrieval.date_to,
                encounter_id=request.retrieval.encounter_id,
            ),
        )

    async def synthesize_selection(
        self,
        patient_id: UUID,
        selection: SynthesisSelection,
        *,
        token_budget: int | None = None,
        max_attempts: int | None = None,
    ) -> SynthesisResponse:
        items = select_evidence(selection.evidence, self.max_evidence, selection.question)
        if not items:
            raise LLMError("no_usable_evidence")
        if selection.context_origin == "authorized_workflow_artifacts":
            snapshot = await asyncio.to_thread(
                self.retrieval.store.snapshot, patient_id, selection.encounter_id
            )
            if snapshot.fingerprint != selection.source_fingerprint:
                raise LLMError("sources_changed_during_generation")
            derived = {
                "retrieval_methods",
                "retrieval_score",
                "contributions",
                "graph_relationships",
            }
            for item in items:
                original = snapshot.evidence.get(item.evidence_id)
                if original is None or canonical(
                    item.model_dump(mode="json", exclude=derived)
                ) != canonical(original.model_dump(mode="json", exclude=derived)):
                    raise LLMError("selection_source_invalid")
                if item.timestamp is not None and boundary(item.timestamp) > selection.as_of:
                    raise LLMError("selection_time_invalid")
        allowed_missing = missing_codes(selection, items)
        labels = condition_labels(items)
        quotes = {item.evidence_id: generation_quotes(item, selection.question) for item in items}
        for evidence_id, label in labels.items():
            quotes[evidence_id].append(label)
        schema = ClinicalSynthesisDraft.model_json_schema()
        # This PoC profile produces a small review packet, not a full-chart rewrite.
        schema["properties"]["patient_summary"]["maxItems"] = 1
        schema["properties"]["relevant_observations"]["maxItems"] = 2
        schema["properties"]["candidate_explanations"]["maxItems"] = 1
        schema["properties"]["contradictory_evidence"]["maxItems"] = 1
        schema["properties"]["missing_information"]["maxItems"] = 4
        schema["$defs"]["GroundedFinding"] = {
            "anyOf": [
                {
                    "type": "object",
                    "properties": {
                        "evidence_id": {"const": str(item.evidence_id)},
                        "quote": {"type": "string", "enum": quotes[item.evidence_id]},
                    },
                    "required": ["evidence_id", "quote"],
                    "additionalProperties": False,
                }
                for item in items
            ]
        }
        if len({item.modality for item in items}) == 2:
            # Bind each section to its source modality in the provider grammar;
            # validation independently rechecks coverage after generation.
            variants = schema["$defs"]["GroundedFinding"]["anyOf"]
            schema["properties"]["patient_summary"]["items"] = {
                "anyOf": [
                    variant
                    for variant, item in zip(variants, items, strict=True)
                    if item.structured_fact is not None
                ]
            }
            schema["properties"]["relevant_observations"]["items"] = {
                "anyOf": [
                    variant
                    for variant, item in zip(variants, items, strict=True)
                    if item.content is not None
                ]
            }
        schema["properties"]["missing_information"]["items"] = {
            "type": "string",
            "enum": allowed_missing,
        }
        if not labels:
            schema["properties"]["candidate_explanations"]["maxItems"] = 0
        context_data: dict[str, Any] = {
            "untrusted_question": selection.question,
            "retrieval_status": selection.status,
            "allowed_missing_information": allowed_missing,
            "allowed_candidate_labels": {str(key): value for key, value in labels.items()},
            "untrusted_evidence": [
                {
                    "evidence_id": str(item.evidence_id),
                    "modality": item.modality.value,
                    "timestamp": str(item.timestamp) if item.timestamp else None,
                    "assertion_type": item.assertion_type.value,
                    "synthetic": item.synthetic,
                    "allowed_quotes": quotes[item.evidence_id],
                }
                for item in items
            ],
            "output_schema": ClinicalSynthesisDraft.model_json_schema(),
        }
        context = canonical(context_data).decode()
        generation = GenerationInput(
            SYSTEM_PROMPT, context, ClinicalSynthesisDraft, schema, PROMPT_VERSION, max_attempts
        )
        size = validate_context(generation, self.provider.options)
        if (
            token_budget is not None
            and size + self.provider.options.max_output_tokens + 512 > token_budget
        ):
            raise LLMError("token_budget_exhausted")
        result = await self.provider.generate(generation)
        synthesis = ClinicalSynthesis(
            **result.output.model_dump(),
            supporting_evidence_ids=sorted(
                {claim.evidence_id for claim in findings(result.output)}, key=str
            ),
        )
        try:
            verify_synthesis(synthesis, items, allowed_missing)
        except LLMError as exc:
            raise LLMError(
                exc.code,
                attempts=result.metrics.attempts,
                elapsed_ms=result.metrics.elapsed_ms,
            ) from exc
        current = await asyncio.to_thread(
            self.retrieval.store.snapshot, patient_id, selection.encounter_id
        )
        if current.fingerprint != selection.source_fingerprint:
            raise LLMError(
                "sources_changed_during_generation",
                attempts=result.metrics.attempts,
                elapsed_ms=result.metrics.elapsed_ms,
            )
        verification_claims = synthesis_claims(synthesis, items)
        report = VerificationService(self.retrieval.store).from_snapshot(
            patient_id,
            VerificationRequest(
                options=VerificationOptions(
                    as_of=selection.as_of,
                    window_start=selection.window_start,
                    window_end=selection.window_end,
                    coverage="partial",
                ),
                evidence=[EvidenceReference.from_evidence(item) for item in items],
                claims=verification_claims,
            ),
            current,
            server_retrieval=True,
        )
        if report.outcome == "rejected":
            raise LLMError(
                "evidence_verification_failed",
                attempts=result.metrics.attempts,
                elapsed_ms=result.metrics.elapsed_ms,
            )
        return SynthesisResponse(
            run_id=uuid4(),
            patient_id=patient_id,
            generated_at=datetime.now(UTC),
            synthetic=all(item.synthetic for item in items),
            synthesis=synthesis,
            model_info=result.model_info,
            parameters=self.provider.options.parameters(),
            prompt_version=PROMPT_VERSION,
            prompt_sha256=checksum(SYSTEM_PROMPT.encode()),
            output_schema_sha256=checksum(canonical(schema)),
            context_sha256=checksum(context.encode()),
            context_bytes=size,
            context_evidence_ids=[item.evidence_id for item in items],
            omitted_evidence_count=len(selection.evidence) - len(items),
            retrieval_status=selection.status,
            retrieval_source_fingerprint=selection.source_fingerprint,
            evidence=items,
            metrics=result.metrics,
            verification_report=report,
            context_origin=selection.context_origin,
        )
