"""Pure local credential/contracts tests; protocol acceptance uses real sockets."""

import time
from uuid import uuid4

import pytest
from mage_med_contracts.mcp import EvidenceToolInput, McpGrant, McpToolName, PatientToolInput
from mage_med_mcp.security import CapabilitySigner, McpBoundaryError, local_endpoint
from pydantic import SecretStr, ValidationError


def grant():
    return McpGrant(
        workflow_id=uuid4(),
        patient_id=uuid4(),
        trace_id=uuid4(),
        tools=[McpToolName.NOTES],
        expires_at=int(time.time()) + 60,
    )


def test_signed_scope_cannot_be_forged_or_replayed_after_expiry():
    signer = CapabilitySigner(SecretStr("test-only-signer-key-at-least-32-chars"))
    approved = grant()
    token = signer.sign(approved)
    assert signer.verify(token) == approved
    for bad in (
        token[:-1] + ("0" if token[-1] != "0" else "1"),
        "not-a-token",
        signer.sign(approved.model_copy(update={"expires_at": 0})),
    ):
        with pytest.raises(McpBoundaryError, match="mcp_auth_required"):
            signer.verify(bad)
    with pytest.raises(McpBoundaryError, match="mcp_unavailable"):
        CapabilitySigner(None).sign(approved)


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1/mcp",
        "http://localhost/mcp",
        "http://example.com/mcp",
        "http://127.0.0.1/mcp?token=secret",
        "http://u:p@127.0.0.1/mcp",
    ],
)
def test_hosted_or_redirect_capable_endpoint_configuration_rejected(url):
    with pytest.raises(ValueError):
        local_endpoint(url)


@pytest.mark.parametrize("limit", [True, 0, -1, 9, "3"])
def test_strict_call_limits(limit):
    with pytest.raises(ValidationError):
        PatientToolInput(patient_id=uuid4(), limit=limit)


def test_query_contract_rejects_ambiguous_or_unsafe_shapes():
    with pytest.raises(ValidationError):
        PatientToolInput(patient_id=uuid4(), sql="DELETE FROM patients")
    with pytest.raises(ValidationError):
        EvidenceToolInput(patient_id=uuid4(), query=" ")
    with pytest.raises(ValidationError):
        EvidenceToolInput(
            patient_id=uuid4(), query="history", date_from="2026-12-01", date_to="2026-01-01"
        )
