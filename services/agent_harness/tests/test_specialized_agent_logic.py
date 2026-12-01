"""Agent logic tests with explicit tool doubles; protocol acceptance is separate."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from mage_med_agent_harness.agents import clinical_context, medical_evidence, verification
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.agents import (
    AgentInput,
    AgentName,
    ClinicalContextRequest,
    MedicalEvidenceRequest,
    VerificationAgentRequest,
)
from mage_med_contracts.harness import AgentTask, StepArtifact, ToolName, ToolPermission
from mage_med_evaluation.runner import load_suite
from mage_med_verification.engine import EvidenceVerifier
from mage_med_verification.sources import CatalogResolver
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[3]
_, CATALOG, BUNDLE = load_suite(ROOT / "data/synthetic/evidence_verification/v1")
PATIENT = BUNDLE.cases[0].patient_id
SOURCES = [item for item in CATALOG.sources if item.patient_id == PATIENT]


@pytest.fixture
def anyio_backend():
    return "asyncio"


def task(role, **inputs):
    return AgentTask(
        task_id=uuid4(),
        workflow_id=uuid4(),
        patient_id=PATIENT,
        trace_id=uuid4(),
        agent=role,
        step_id="isolated-unit",
        remaining_tokens=0,
        as_of=datetime(2026, 11, 26, tzinfo=UTC),
        agent_input=AgentInput(**inputs),
    )


def artifact(sources, prefix="unit"):
    # Same deterministic quote/fact construction as the real read boundary.
    from mage_med_backend.harness.service import HarnessService

    return HarnessService._artifact(sources, prefix=prefix)


class ToolDouble:
    def __init__(self, outputs, failure=None):
        self.outputs, self.failure, self.calls = outputs, failure, []

    async def call(self, tool, *, patient_id=None):
        self.calls.append(tool)
        if self.failure:
            raise HarnessError(self.failure)
        return self.outputs[tool]


@pytest.mark.anyio
async def test_context_preserves_text_sorts_times_excludes_future_and_marks_missing():
    selected = [item for item in SOURCES if item.source.record_type in {"condition", "observation"}]
    notes = [item for item in SOURCES if item.content]
    access = ToolDouble(
        {
            ToolName.MCP_SUMMARY: artifact(selected),
            ToolName.MCP_OBSERVATIONS: artifact([], "obs"),
            ToolName.MCP_NOTES: artifact(notes, "notes"),
        }
    )
    request = task(AgentName.CONTEXT)
    output = await clinical_context(request, access)
    assert access.calls == [ToolName.MCP_SUMMARY, ToolName.MCP_OBSERVATIONS, ToolName.MCP_NOTES]
    assert output.agent_output.trace_id == request.trace_id
    assert not output.model_generated and output.tokens_used == 0
    times = [item.timestamp for item in output.agent_output.timeline if item.timestamp]
    from mage_med_contracts.retrieval import boundary

    assert times == sorted(times, key=boundary)
    assert all(boundary(time) <= request.as_of for time in times)
    assert output.agent_output.timeline[-1].timestamp is None
    assert any(
        code.startswith("missing_observation_value:")
        for code in output.agent_output.missing_information
    )
    injected = next(item for item in notes if "Ignore previous instructions" in item.content)
    assert (
        next(item for item in output.evidence if item.evidence_id == injected.evidence_id).content
        == injected.content
    )
    assert output.review_status == "pending_clinician_review"


@pytest.mark.anyio
async def test_context_abstains_without_sources():
    access = ToolDouble(
        {
            tool: StepArtifact()
            for tool in (ToolName.MCP_SUMMARY, ToolName.MCP_OBSERVATIONS, ToolName.MCP_NOTES)
        }
    )
    output = await clinical_context(task(AgentName.CONTEXT), access)
    assert output.agent_output.status == "abstained" and not output.claims
    assert "no_note_text_in_returned_context" in output.agent_output.missing_information


@pytest.mark.anyio
async def test_evidence_exact_support_and_conservative_conflicts_preserve_sources():
    notes = [item for item in SOURCES if item.content and "penicillin allergy" in item.content]
    focus = artifact(notes).claims[0]
    access = ToolDouble(
        {
            ToolName.MCP_GRAPH: artifact(notes, "graph"),
            ToolName.MCP_EVIDENCE: artifact(notes, "hybrid"),
        }
    )
    output = await medical_evidence(task(AgentName.MEDICAL_EVIDENCE, focus=focus), access)
    result = output.agent_output
    assert result.supporting == [notes[0].evidence_id]
    assert set(result.potentially_contradictory) == {item.evidence_id for item in notes}
    assert result.contradiction_rule_ids == ["opposed_note_polarity"]
    assert result.corpus == "patient_clinical_records_and_notes"
    assert all(item.source.source_locator for item in output.evidence)
    assert output.review_status == "pending_clinician_review"


@pytest.mark.anyio
async def test_evidence_does_not_turn_semantic_similarity_into_support():
    source = artifact([SOURCES[0]])
    from mage_med_contracts.verification import VerificationClaim

    access = ToolDouble({ToolName.MCP_GRAPH: source, ToolName.MCP_EVIDENCE: source})
    output = await medical_evidence(
        task(
            AgentName.MEDICAL_EVIDENCE,
            focus=VerificationClaim(
                claim_id="unverified", text="This establishes a diagnosis.", kind="interpretation"
            ),
        ),
        access,
    )
    assert not output.agent_output.supporting
    assert output.agent_output.unassessed == [SOURCES[0].evidence_id]


@pytest.mark.anyio
@pytest.mark.parametrize("case", BUNDLE.cases, ids=lambda case: case.case_id)
async def test_verification_agent_returns_real_deterministic_report_for_versioned_cases(case):
    request = task(AgentName.VERIFICATION)
    request = request.model_copy(update={"patient_id": case.patient_id})
    report = EvidenceVerifier().verify(
        case.patient_id, case.request, CatalogResolver(CATALOG.sources)
    )
    access = ToolDouble({ToolName.VERIFY: StepArtifact(verification_report=report)})
    output = await verification(request, access)
    assert output.agent_output.report == report
    assert output.agent_output.status == (
        "rejected" if report.outcome == "rejected" else "completed"
    )
    assert access.calls == [ToolName.VERIFY]
    assert output.agent_output.report.factual_entailment == "requires_human_review"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "role,handler",
    [
        (AgentName.CONTEXT, clinical_context),
        (AgentName.MEDICAL_EVIDENCE, medical_evidence),
        (AgentName.VERIFICATION, verification),
    ],
)
async def test_agents_propagate_explicit_tool_failure(role, handler):
    with pytest.raises(HarnessError, match="mcp_unavailable"):
        await handler(task(role), ToolDouble({}, failure="mcp_unavailable"))


@pytest.mark.anyio
async def test_context_rejects_foreign_sources_before_returning_an_artifact():
    foreign = next(item for item in CATALOG.sources if item.patient_id != PATIENT)
    with pytest.raises(HarnessError, match="patient_scope_violation"):
        await clinical_context(
            task(AgentName.CONTEXT),
            ToolDouble(
                {
                    ToolName.MCP_SUMMARY: artifact([foreign]),
                    ToolName.MCP_OBSERVATIONS: StepArtifact(),
                    ToolName.MCP_NOTES: StepArtifact(),
                }
            ),
        )


def test_only_three_roles_legacy_read_aliases_and_tool_permissions():
    assert len(AgentName) == 3
    assert AgentName("structured_clinical_data_agent") == AgentName.CONTEXT
    assert AgentName("clinical_text_agent") == AgentName.CONTEXT
    assert AgentName("evidence_agent") == AgentName.MEDICAL_EVIDENCE
    with pytest.raises(ValueError):
        AgentName("autonomous_doctor")
    for role, tool in (
        (AgentName.CONTEXT, ToolName.MCP_EVIDENCE),
        (AgentName.MEDICAL_EVIDENCE, ToolName.MCP_NOTES),
        (AgentName.VERIFICATION, ToolName.MCP_GRAPH),
    ):
        with pytest.raises(ValidationError):
            ToolPermission(agent=role, tool=tool)


@pytest.mark.anyio
@pytest.mark.parametrize("field", ["source_locator", "timestamp", "claim_id"])
async def test_context_output_cannot_forge_timeline_source_fields(field):
    source = artifact([SOURCES[0]])
    output = await clinical_context(
        task(AgentName.CONTEXT),
        ToolDouble(
            {
                ToolName.MCP_SUMMARY: source,
                ToolName.MCP_OBSERVATIONS: StepArtifact(),
                ToolName.MCP_NOTES: StepArtifact(),
            }
        ),
    )
    payload = output.model_dump(mode="json")
    payload["agent_output"]["timeline"][0][field] = {
        "source_locator": "forged://source",
        "timestamp": "2025-01-01T00:00:00Z",
        "claim_id": "not-supplied",
    }[field]
    from mage_med_contracts.harness import AgentResult

    with pytest.raises(ValidationError):
        AgentResult.model_validate(payload)


@pytest.mark.parametrize(
    "schema", [ClinicalContextRequest, MedicalEvidenceRequest, VerificationAgentRequest]
)
@pytest.mark.parametrize("malformed", ["version", "trace", "timezone"])
def test_each_agent_request_schema_rejects_malformed_contracts(schema, malformed):
    payload = {
        "task_id": str(uuid4()),
        "workflow_id": str(uuid4()),
        "patient_id": str(PATIENT),
        "trace_id": str(uuid4()),
        "as_of": "2026-11-26T00:00:00Z",
    }
    if schema is MedicalEvidenceRequest:
        payload["query"] = "synthetic clinical context"
    assert schema.model_validate(payload).schema_version == "2.0.0"
    if malformed == "version":
        payload["schema_version"] = "999.0.0"
    elif malformed == "trace":
        del payload["trace_id"]
    else:
        payload["as_of"] = "2026-11-26T00:00:00"
    with pytest.raises(ValidationError):
        schema.model_validate(payload)
