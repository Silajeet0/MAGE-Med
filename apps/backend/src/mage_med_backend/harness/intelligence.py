"""Trusted generation/composition adapters. The Agent Harness owns all execution."""

from collections.abc import Callable
from uuid import UUID

from mage_med_agent_harness.ports import WorkflowStore
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.agents import (
    ClinicalContextResult,
    MedicalEvidenceResult,
    VerificationAgentResult,
)
from mage_med_contracts.generation import SynthesisSelection
from mage_med_contracts.harness import StepArtifact, WorkflowContext
from mage_med_contracts.intelligence import ClinicalReviewPacket
from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_generation.provider import LLMError, canonical

from mage_med_backend.generation.service import SynthesisService, synthesis_claims
from mage_med_backend.reference.generation import synthesize_references
from mage_med_backend.reference.verification import ReferenceVerifier
from mage_med_backend.retrieval.store import PatientSnapshot


class IntelligenceOperations:
    def __init__(
        self,
        store: WorkflowStore,
        source_guard: Callable[[WorkflowContext], PatientSnapshot],
        synthesis: SynthesisService | None,
        reference_verifier: ReferenceVerifier | None = None,
    ) -> None:
        self.store, self.guard, self.synthesis = store, source_guard, synthesis
        self.reference_verifier = reference_verifier

    def combined_sources(
        self, context: WorkflowContext, artifacts: list[StepArtifact]
    ) -> list[RetrievedEvidence]:
        snapshot = self.guard(context)
        selected: dict[UUID, RetrievedEvidence] = {}
        derived = {"retrieval_methods", "retrieval_score", "contributions", "graph_relationships"}
        # Retain native hybrid scores when a source is also present in a context read.
        ordered = sorted(
            artifacts, key=lambda artifact: isinstance(artifact.agent_output, MedicalEvidenceResult)
        )
        for artifact in ordered:
            for item in artifact.evidence:
                source = snapshot.evidence.get(item.evidence_id)
                if source is None or canonical(
                    source.model_dump(mode="json", exclude=derived)
                ) != canonical(item.model_dump(mode="json", exclude=derived)):
                    raise HarnessError("inconsistent_evidence")
                previous = selected.get(item.evidence_id)
                if (
                    previous is not None
                    and (previous.contributions or previous.graph_relationships)
                    and not (item.contributions or item.graph_relationships)
                ):
                    # Canonical verification reads must retain authentic retrieval metadata.
                    continue
                selected[item.evidence_id] = item
        return sorted(
            selected.values(), key=lambda item: (-item.retrieval_score, str(item.evidence_id))
        )

    async def generate(self, context: WorkflowContext, budget: int) -> StepArtifact:
        artifacts = self.store.artifacts(context.patient_id, context.workflow_id)
        medical = next(
            (
                artifact
                for artifact in artifacts
                if isinstance(artifact.agent_output, MedicalEvidenceResult)
            ),
            None,
        )
        if medical is None or (not medical.evidence and medical.reference_retrieval is None):
            raise HarnessError("no_retrieved_evidence")
        if self.synthesis is None:
            raise HarnessError("llm_unavailable")
        selected = self.combined_sources(context, artifacts)
        missing = sorted(
            {
                code
                for artifact in artifacts
                if artifact.agent_output is not None
                for code in artifact.agent_output.missing_information
            }
        )
        try:
            if context.reference_request is not None:
                if medical.reference_retrieval is None or self.reference_verifier is None:
                    raise HarnessError("reference_unavailable")
                result = await synthesize_references(
                    self.synthesis,
                    self.reference_verifier,
                    context.patient_id,
                    selected,
                    medical.reference_retrieval,
                    context.agent_input.query,
                    context.source_snapshot_sha256,
                    context.as_of,
                    missing,
                    budget,
                )
            else:
                result = await self.synthesis.synthesize_selection(
                    context.patient_id,
                    SynthesisSelection(
                        question=context.agent_input.query,
                        evidence=selected,
                        source_fingerprint=context.source_snapshot_sha256,
                        as_of=context.as_of,
                        status="degraded",
                        context_origin="authorized_workflow_artifacts",
                        missing=missing,
                        window_end=context.as_of,
                    ),
                    token_budget=budget,
                    max_attempts=1,
                )
        except LLMError as exc:
            code = (
                "llm_timeout"
                if exc.code == "generation_timeout"
                else "llm_unavailable"
                if exc.code
                in {
                    "provider_unavailable",
                    "model_or_api_unavailable",
                    "model_not_available",
                    "provider_request_rejected",
                }
                else "llm_invalid_citations"
                if exc.code
                in {
                    "citation_or_source_excerpt_invalid",
                    "supporting_evidence_ids_invalid",
                    "unsupported_candidate_explanation",
                    "conflict_sources_invalid",
                    "evidence_verification_failed",
                }
                else "llm_context_limit"
                if exc.code in {"context_limit_exceeded", "context_evidence_too_large"}
                else "sources_changed"
                if exc.code == "sources_changed_during_generation"
                else "token_budget_exhausted"
                if exc.code == "token_budget_exhausted"
                else "llm_output_invalid"
            )
            raise HarnessError(code) from None
        if result.metrics.prompt_tokens is None or result.metrics.completion_tokens is None:
            raise HarnessError("llm_usage_unavailable")
        if result.synthetic != context.synthetic or result.metrics.attempts != 1:
            raise HarnessError("generation_artifact_invalid")
        self.guard(context)
        return StepArtifact(
            evidence=result.evidence,
            claims=synthesis_claims(
                result.synthesis, result.evidence, prefix="intelligence-synthesis"
            ),
            model_generated=True,
            assertion_class="model_inferred",
            synthesis=result,
            tokens_used=result.metrics.prompt_tokens + result.metrics.completion_tokens,
        )

    async def compose(self, context: WorkflowContext, budget: int) -> StepArtifact:
        artifacts = self.store.artifacts(context.patient_id, context.workflow_id)
        clinical = next(
            (
                a.agent_output
                for a in artifacts
                if isinstance(a.agent_output, ClinicalContextResult)
            ),
            None,
        )
        medical = next(
            (
                a.agent_output
                for a in artifacts
                if isinstance(a.agent_output, MedicalEvidenceResult)
            ),
            None,
        )
        verified = next(
            (
                a.agent_output
                for a in artifacts
                if isinstance(a.agent_output, VerificationAgentResult)
            ),
            None,
        )
        generation = next((a.synthesis for a in artifacts if a.synthesis is not None), None)
        report = self.store.view(context.patient_id, context.workflow_id).verification
        if (
            clinical is None
            or medical is None
            or verified is None
            or generation is None
            or report is None
        ):
            raise HarnessError("generation_artifact_invalid")
        if (
            report.reference_integrity != "passed"
            or verified.report.reference_integrity != "passed"
        ):
            raise HarnessError("evidence_verification_failed")
        missing = set(
            clinical.missing_information
            + medical.missing_information
            + generation.synthesis.missing_information
        )
        missing.update(
            issue.code
            for issue in report.issues
            if issue.code.startswith("missing_")
            or issue.code
            in {"incomplete_evidence_context", "unknown_event_time", "source_unit_not_supplied"}
        )
        packet = ClinicalReviewPacket(
            evidence_package=generation.evidence_package,
            workflow_id=context.workflow_id,
            patient_id=context.patient_id,
            trace_id=context.trace_id,
            clinician_question=context.agent_input.query,
            synthetic=context.synthetic,
            as_of=context.as_of,
            source_snapshot_sha256=context.source_snapshot_sha256,
            clinical_context=clinical,
            medical_evidence=medical,
            generation=generation,
            verification_agent=verified,
            verification=report,
            evidence=self.combined_sources(context, artifacts),
            missing_information=sorted(missing),
            unsupported_claim_ids=[
                claim.claim_id for claim in report.claims if claim.outcome == "rejected"
            ],
            human_review_claim_ids=[
                claim.claim_id
                for claim in report.claims
                if claim.outcome == "requires_human_review"
            ],
            verification_warnings=[issue for issue in report.issues if issue.severity == "warning"],
        )
        return StepArtifact(
            review_packet=packet, model_generated=True, assertion_class="model_inferred"
        )
