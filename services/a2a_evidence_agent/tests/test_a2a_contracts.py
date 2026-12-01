"""Pure local security/contract tests, separate from real protocol acceptance."""

import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from mage_med_agent_harness.a2a_client import HarnessA2AClient
from mage_med_agent_harness.a2a_protocol import (
    DelegationSigner,
    endpoint,
    exact_result,
    pack,
    unpack,
)
from mage_med_agent_harness.state import HarnessError
from mage_med_contracts.a2a import DelegationGrant, EvidenceDelegation
from mage_med_contracts.agents import AgentInput, AgentName
from mage_med_contracts.harness import AgentTask, StepArtifact
from mage_med_contracts.verification import VerificationClaim
from pydantic import SecretStr, ValidationError


def make_task():
    return AgentTask(
        task_id=uuid4(),
        workflow_id=uuid4(),
        patient_id=uuid4(),
        trace_id=uuid4(),
        agent=AgentName.MEDICAL_EVIDENCE,
        step_id="medical_evidence",
        remaining_tokens=0,
        as_of=datetime.now(UTC),
        deadline_at=datetime.now(UTC) + timedelta(seconds=10),
    )


@pytest.mark.parametrize(
    "value",
    [
        "https://127.0.0.1:9001",
        "http://localhost:9001",
        "http://example.com:9001",
        "http://127.0.0.1",
        "http://127.0.0.1:9001/private",
        "http://user:pass@127.0.0.1:9001",
    ],
)
def test_remote_or_ambiguous_endpoints_are_rejected(value):
    with pytest.raises(ValueError):
        endpoint(value)


@pytest.mark.parametrize("change", ["role", "tokens", "whole_context", "tools"])
def test_delegation_rejects_wrong_role_or_expanded_payload(change):
    task = make_task()
    artifacts = {}
    if change == "role":
        task = task.model_copy(update={"agent": AgentName.CONTEXT})
    elif change == "tokens":
        task = task.model_copy(update={"remaining_tokens": 1})
    elif change == "whole_context":
        task = task.model_copy(
            update={"input_evidence_ids": [uuid4()], "agent_input": AgentInput()}
        )
    else:
        artifacts = {"execute_medication_order": StepArtifact()}
    with pytest.raises(ValidationError):
        EvidenceDelegation(phase="prepare", task=task, tool_artifacts=artifacts)


def test_delegation_credentials_expire_and_cannot_be_forged():
    signer = DelegationSigner(SecretStr("test-only-private-a2a-key-at-least-32-chars"))
    task = make_task()
    grant = DelegationGrant(
        patient_id=task.patient_id,
        workflow_id=task.workflow_id,
        agent_task_id=task.task_id,
        trace_id=task.trace_id,
        payload_sha256="a" * 64,
        expires_at=int(time.time()) + 10,
    )
    token = signer.sign(grant)
    assert signer.verify(token) == grant
    for bad in (token + "a", signer.sign(grant.model_copy(update={"expires_at": 1}))):
        with pytest.raises(HarnessError, match="a2a_scope_denied"):
            signer.verify(bad)


def test_authorization_is_bounded_by_actual_workflow_deadline():
    task = make_task()
    signer_key = SecretStr("test-only-private-a2a-key-at-least-32-chars")
    client = HarnessA2AClient(
        "http://127.0.0.1:9001", signer_key, timeout_seconds=60, trace=lambda *args: None
    )
    request = EvidenceDelegation(phase="prepare", task=task)
    http = AsyncClient(trust_env=False)
    client.authorize(http, request)
    grant = DelegationSigner(signer_key).verify(http.headers["Authorization"][7:])
    assert grant.expires_at <= int(task.deadline_at.timestamp())


def test_exact_artifact_comparison_and_wire_preserve_boolean_integer_and_float_types():
    claim = VerificationClaim(
        claim_id="synthetic-wire-only",
        kind="structured_fact",
        text="Synthetic serialization fixture, not a clinical assertion.",
        structured_fact={"synthetic_value": 1},
    )
    assert exact_result(unpack([pack(claim)], VerificationClaim), claim)
    assert not exact_result(
        claim, claim.model_copy(update={"structured_fact": {"synthetic_value": True}})
    )
    assert not exact_result(
        claim, claim.model_copy(update={"structured_fact": {"synthetic_value": 1.0}})
    )
