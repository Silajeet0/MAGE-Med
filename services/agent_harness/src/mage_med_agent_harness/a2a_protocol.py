"""Shared A2A wire framing and private local delegation credentials."""

import base64
import hashlib
import hmac
import json
import logging
import time
from collections.abc import Sequence
from typing import TypeVar
from urllib.parse import urlsplit

from a2a.helpers.proto_helpers import get_data_parts, new_data_part
from a2a.types.a2a_pb2 import Part
from mage_med_contracts.a2a import DelegationGrant
from pydantic import BaseModel, SecretStr

from mage_med_agent_harness.state import HarnessError

MEDIA_TYPE = "application/vnd.mage-med.evidence+json"
SKILL = "medical-evidence-readonly"
NAME = "MAGE-Med Medical Evidence Agent"
T = TypeVar("T", bound=BaseModel)


def private_sdk_logs() -> None:
    """SDK debug diagnostics can contain payloads; use our content-free ledger instead."""
    log = logging.getLogger("a2a")
    log.handlers = [logging.NullHandler()]
    log.propagate = False


def endpoint(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or parsed.port is None
        or not 1 <= parsed.port <= 65535
    ):
        raise ValueError("A2A endpoint requires a literal loopback HTTP origin and explicit port")
    return value.rstrip("/")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def exact_result(left: BaseModel, right: BaseModel) -> bool:
    """Python equality treats True/1/1.0 as equal; clinical wire comparisons must not."""
    return json.dumps(left.model_dump(mode="json"), sort_keys=True, allow_nan=False) == json.dumps(
        right.model_dump(mode="json"), sort_keys=True, allow_nan=False
    )


def pack(value: BaseModel) -> Part:
    # Protobuf Value otherwise changes integers to doubles, altering exact clinical facts.
    raw = value.model_dump_json()
    if len(raw.encode()) > 512 * 1024:
        raise HarnessError("a2a_invalid_payload")
    return new_data_part(
        {"contract": "mage-med-a2a-1.0.0", "payload_json": raw}, media_type=MEDIA_TYPE
    )


def payload(parts: Sequence[Part]) -> str:
    if len(parts) != 1 or parts[0].media_type != MEDIA_TYPE or not parts[0].HasField("data"):
        raise HarnessError("a2a_invalid_payload")
    values = get_data_parts(parts)
    value = values[0] if len(values) == 1 else None
    if (
        not isinstance(value, dict)
        or set(value) != {"contract", "payload_json"}
        or value.get("contract") != "mage-med-a2a-1.0.0"
        or not isinstance(value.get("payload_json"), str)
        or len(value["payload_json"].encode()) > 512 * 1024
    ):
        raise HarnessError("a2a_invalid_payload")
    return str(value["payload_json"])


def unpack(parts: Sequence[Part], schema: type[T]) -> T:
    return schema.model_validate_json(payload(parts))


class DelegationSigner:
    def __init__(self, key: SecretStr | None) -> None:
        self.key = key

    def sign(self, grant: DelegationGrant) -> str:
        if self.key is None:
            raise HarnessError("a2a_unavailable")
        body = base64.urlsafe_b64encode(grant.model_dump_json().encode()).rstrip(b"=").decode()
        mac = hmac.new(
            self.key.get_secret_value().encode(), body.encode(), hashlib.sha256
        ).hexdigest()
        return body + "." + mac

    def verify(self, token: str) -> DelegationGrant:
        if self.key is None:
            raise HarnessError("a2a_unavailable")
        try:
            if len(token) > 4096:
                raise ValueError("credential bound")
            body, mac = token.split(".")
            expected = hmac.new(
                self.key.get_secret_value().encode(), body.encode(), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(mac, expected):
                raise ValueError("signature")
            grant = DelegationGrant.model_validate_json(
                base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
            )
            if not time.time() < grant.expires_at <= time.time() + 660:
                raise ValueError("expiry")
            return grant
        except Exception:
            raise HarnessError("a2a_scope_denied") from None
