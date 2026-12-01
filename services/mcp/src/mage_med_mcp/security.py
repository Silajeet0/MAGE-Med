"""Local out-of-band capability credentials; no OAuth/identity-provider simulation."""

import base64
import hashlib
import hmac
import time
from urllib.parse import urlsplit

from mage_med_contracts.mcp import McpGrant
from pydantic import SecretStr


class McpBoundaryError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = (
            code
            if code
            in {
                "mcp_unavailable",
                "mcp_timeout",
                "mcp_invalid_arguments",
                "mcp_scope_denied",
                "mcp_tool_denied",
                "mcp_invalid_result",
                "mcp_schema_mismatch",
                "mcp_source_unavailable",
                "mcp_auth_required",
                "mcp_execution_inactive",
                "mcp_source_changed",
            }
            else "mcp_unavailable"
        )
        super().__init__(self.code)


def local_endpoint(url: str) -> str:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path != "/mcp"
    ):
        raise ValueError("MCP endpoint must be a literal loopback HTTP /mcp URL")
    return url


class CapabilitySigner:
    def __init__(self, key: SecretStr | None) -> None:
        self._key = key

    def sign(self, grant: McpGrant) -> str:
        if self._key is None:
            raise McpBoundaryError("mcp_unavailable")
        body = base64.urlsafe_b64encode(grant.model_dump_json().encode()).rstrip(b"=")
        signature = hmac.new(
            self._key.get_secret_value().encode(), body, hashlib.sha256
        ).hexdigest()
        return body.decode() + "." + signature

    def verify(self, token: str) -> McpGrant:
        if self._key is None:
            raise McpBoundaryError("mcp_unavailable")
        try:
            if len(token) > 4096:
                raise ValueError("credential too large")
            body, signature = token.split(".")
            expected = hmac.new(
                self._key.get_secret_value().encode(), body.encode(), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(expected, signature):
                raise ValueError("invalid signature")
            grant = McpGrant.model_validate_json(
                base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
            )
            if not time.time() < grant.expires_at <= time.time() + 660:
                raise ValueError("invalid expiry")
            return grant
        except Exception:
            raise McpBoundaryError("mcp_auth_required") from None
