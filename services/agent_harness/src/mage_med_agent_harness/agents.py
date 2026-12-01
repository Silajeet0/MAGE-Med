"""Exactly three bounded, deterministic agents with no database or network access."""

from datetime import UTC, datetime
from typing import Any

from mage_med_contracts.agents import (
    AgentCapability,
    AgentName,
    ClinicalContextRequest,
    ClinicalContextResult,
    MedicalEvidenceRequest,
    MedicalEvidenceResult,
    TimelineFact,
    VerificationAgentRequest,
    VerificationAgentResult,
)
from mage_med_contracts.harness import AgentResult, AgentTask, StepArtifact, ToolName
from mage_med_contracts.mcp import McpToolName
from mage_med_contracts.retrieval import RetrievedEvidence, boundary
from mage_med_contracts.verification import VerificationOptions
from mage_med_verification.engine import source_quote, subset
from mage_med_verification.rules import OpposedNotePolarityRule, SameMeasurementRule

from mage_med_agent_harness.registry import AgentAccess
from mage_med_agent_harness.state import HarnessError

FAILURES = [
    "tool_denied",
    "patient_scope_violation",
    "step_timeout",
    "workflow_timeout",
    "tool_budget_exhausted",
    "step_budget_exhausted",
    "execution_cancelled",
    "mcp_unavailable",
    "mcp_timeout",
    "mcp_invalid_result",
    "mcp_source_unavailable",
    "sources_changed",
    "evidence_verification_failed",
    "insufficient_evidence",
]


def capabilities(timeout_seconds: float) -> list[AgentCapability]:
    return [
        AgentCapability(
            agent=AgentName.CONTEXT,
            request_schema="ClinicalContextRequest",
            result_schema="ClinicalContextResult",
            allowed_mcp_tools=[McpToolName.SUMMARY, McpToolName.OBSERVATIONS, McpToolName.NOTES],
            max_tool_calls=3,
            max_output_evidence=24,
            timeout_seconds=timeout_seconds,
            failure_states=FAILURES,
        ),
        AgentCapability(
            agent=AgentName.MEDICAL_EVIDENCE,
            schema_version="3.0.0",
            execution_transport="a2a_jsonrpc",
            request_schema="MedicalEvidenceRequest",
            result_schema="MedicalEvidenceResult",
            allowed_mcp_tools=[McpToolName.GRAPH, McpToolName.EVIDENCE],
            max_tool_calls=2,
            max_output_evidence=16,
            timeout_seconds=timeout_seconds,
            failure_states=[
                *FAILURES,
                "a2a_unavailable",
                "a2a_timeout",
                "a2a_scope_denied",
                "a2a_invalid_payload",
                "a2a_invalid_card",
                "a2a_invalid_artifact",
                "a2a_task_failed",
            ],
        ),
        AgentCapability(
            agent=AgentName.VERIFICATION,
            request_schema="VerificationAgentRequest",
            result_schema="VerificationAgentResult",
            allowed_mcp_tools=[],
            allowed_local_tools=["verify_evidence"],
            max_tool_calls=1,
            max_output_evidence=64,
            timeout_seconds=timeout_seconds,
            failure_states=FAILURES,
        ),
    ]


def identity(task: AgentTask, expected: AgentName) -> dict[str, Any]:
    if task.agent != expected or task.as_of is None:
        raise HarnessError("agent_result_scope_violation")
    return {
        "task_id": task.task_id,
        "workflow_id": task.workflow_id,
        "patient_id": task.patient_id,
        "trace_id": task.trace_id,
        "as_of": task.as_of,
    }


def merge(task: AgentTask, artifacts: list[StepArtifact]) -> StepArtifact:
    evidence: dict[Any, RetrievedEvidence] = {}
    claims: dict[Any, Any] = {}
    for artifact in artifacts:
        for item in artifact.evidence:
            if item.patient_id != task.patient_id or any(
                rel.patient_id != task.patient_id for rel in item.graph_relationships
            ):
                raise HarnessError("patient_scope_violation")
            if (
                task.as_of is not None
                and item.timestamp is not None
                and boundary(item.timestamp) > task.as_of
            ):
                continue
            old = evidence.get(item.evidence_id)
            derived = {
                "retrieval_methods",
                "retrieval_score",
                "contributions",
                "graph_relationships",
            }
            if old is not None and old.model_dump(exclude=derived) != item.model_dump(
                exclude=derived
            ):
                raise HarnessError("inconsistent_evidence")
            # Prefer the hybrid artifact so native fusion contributions survive.
            evidence[item.evidence_id] = item
        for claim in artifact.claims:
            if claim.patient_id not in {None, task.patient_id}:
                raise HarnessError("patient_scope_violation")
            claims[claim.claim_id] = claim
    retained = set(evidence)
    return StepArtifact(
        evidence=list(evidence.values()),
        claims=[claim for claim in claims.values() if set(claim.citations) <= retained],
    )


def result(task: AgentTask, artifact: StepArtifact, output: Any) -> AgentResult:
    return AgentResult(
        **artifact.model_dump(exclude={"agent_output"}),
        task_id=task.task_id,
        workflow_id=task.workflow_id,
        patient_id=task.patient_id,
        agent=task.agent,
        agent_output=output,
    )


async def clinical_context(task: AgentTask, access: AgentAccess) -> AgentResult:
    request = ClinicalContextRequest(**identity(task, AgentName.CONTEXT))
    reads = [
        await access.call(tool)
        for tool in (ToolName.MCP_SUMMARY, ToolName.MCP_OBSERVATIONS, ToolName.MCP_NOTES)
    ]
    artifact = merge(task, reads)
    claims = {
        evidence_id: claim.claim_id for claim in artifact.claims for evidence_id in claim.citations
    }
    ordered = sorted(
        artifact.evidence,
        key=lambda item: (
            item.timestamp is None,
            boundary(item.timestamp)
            if item.timestamp is not None
            else datetime.max.replace(tzinfo=UTC),
            str(item.evidence_id),
        ),
    )
    missing = ["bounded_context_not_complete_chart"]
    if not any(item.content for item in ordered):
        missing.append("no_note_text_in_returned_context")
    if not any(item.structured_fact for item in ordered):
        missing.append("no_structured_facts_in_returned_context")
    for item in ordered:
        if item.timestamp is None:
            missing.append(f"unknown_event_time:{item.evidence_id}")
        fact = item.structured_fact or {}
        if (
            item.source.record_type == "observation"
            and fact.get("value_quantity") is None
            and fact.get("value_text") is None
        ):
            missing.append(f"missing_observation_value:{item.evidence_id}")
    summary = reads[0].mcp_output.summary if reads[0].mcp_output else None
    if summary:
        for field in (
            "encounter_count",
            "condition_count",
            "observation_count",
            "medication_request_count",
            "allergy_count",
            "note_count",
        ):
            if getattr(summary, field) == 0:
                missing.append(f"no_imported_records:{field}")
        if summary.birth_date is None:
            missing.append("birth_date_not_supplied")
    output = ClinicalContextResult(
        **request.model_dump(),
        status="completed" if ordered else "abstained",
        evidence_ids=[item.evidence_id for item in ordered],
        claim_ids=[claim.claim_id for claim in artifact.claims],
        missing_information=missing,
        limitations=[
            "Exact source text and fields only; no clinical interpretation.",
            "Unknown event times are listed last; future events are excluded.",
            "Source assertions, negation, uncertainty and experiencer are not rewritten.",
        ],
        timeline=[
            TimelineFact(
                evidence_id=item.evidence_id,
                claim_id=claims[item.evidence_id],
                timestamp=item.timestamp,
                record_type=item.source.record_type,
                source_locator=item.source.source_locator,
            )
            for item in ordered
        ],
    )
    return result(task, artifact, output)


async def medical_evidence(task: AgentTask, access: AgentAccess) -> AgentResult:
    request = MedicalEvidenceRequest(
        **identity(task, AgentName.MEDICAL_EVIDENCE),
        query=task.agent_input.query,
        focus=task.agent_input.focus,
    )
    if request.focus and request.focus.patient_id not in {None, task.patient_id}:
        raise HarnessError("patient_scope_violation")
    artifact = merge(
        task, [await access.call(ToolName.MCP_GRAPH), await access.call(ToolName.MCP_EVIDENCE)]
    )
    supporting = []
    for item in artifact.evidence:
        focus = request.focus
        if focus and (
            (focus.kind == "source_quote" and source_quote(focus.text, item))
            or (
                focus.kind == "structured_fact"
                and subset(focus.structured_fact, item.structured_fact)
            )
        ):
            supporting.append(item.evidence_id)
    options = VerificationOptions(as_of=request.as_of, coverage="partial")
    findings = [
        issue
        for rule in (SameMeasurementRule(), OpposedNotePolarityRule())
        for issue in rule.evaluate(artifact.evidence, options)
    ]
    contradictory = sorted({e for issue in findings for e in issue.evidence_ids}, key=str)
    output = MedicalEvidenceResult(
        **request.model_dump(),
        status="completed" if artifact.evidence else "abstained",
        evidence_ids=[item.evidence_id for item in artifact.evidence],
        claim_ids=[claim.claim_id for claim in artifact.claims],
        supporting=supporting,
        potentially_contradictory=contradictory,
        unassessed=[
            item.evidence_id
            for item in artifact.evidence
            if item.evidence_id not in set(supporting) | set(contradictory)
        ],
        contradiction_rule_ids=sorted({issue.rule_id for issue in findings if issue.rule_id}),
        missing_information=[
            "external_reference_corpus_not_available",
            "bounded_retrieval_not_complete_chart",
        ],
        limitations=[
            "Patient evidence corpus only; no guideline or literature coverage claimed.",
            "Exact correspondence is not factual entailment; conflicts are potential only.",
            "No semantic stance classification or diagnosis is inferred.",
        ],
    )
    return result(task, artifact, output)


async def verification(task: AgentTask, access: AgentAccess) -> AgentResult:
    request = VerificationAgentRequest(
        **identity(task, AgentName.VERIFICATION),
        references=task.agent_input.references,
        claims=task.agent_input.claims,
    )
    artifact = await access.call(ToolName.VERIFY)
    report = artifact.verification_report
    if report is None or report.patient_id != task.patient_id:
        raise HarnessError("agent_result_scope_violation")
    output = VerificationAgentResult(
        **{k: v for k, v in request.model_dump().items() if k not in {"references", "claims"}},
        status="rejected" if report.outcome == "rejected" else "completed",
        evidence_ids=[item.evidence_id for item in artifact.evidence],
        claim_ids=[claim.claim_id for claim in artifact.claims],
        report=report,
        missing_information=sorted(
            {issue.code for issue in report.issues if issue.severity == "warning"}
        ),
        limitations=[
            "Reference integrity and exact source correspondence only; "
            "factual entailment requires human review."
        ],
    )
    return result(task, artifact, output)
