"""Real loopback-only Ollama protocol adapter with bounded schema-constrained requests."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import re
from time import perf_counter
from typing import Any
from urllib.parse import urlsplit

import httpx2
from mage_med_contracts.generation import GenerationMetrics, LLMAvailability, LLMModelInfo
from pydantic import ValidationError

from mage_med_generation.provider import (
    GenerationInput,
    GenerationResult,
    LLMError,
    LLMOptions,
    Output,
    checksum,
    validate_context,
)


def local_endpoint(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise ValueError("LLM endpoint must be a plain loopback HTTP origin")
    host = parsed.hostname or ""
    if host == "localhost":
        host = "127.0.0.1"  # Avoid DNS/proxy resolution for patient-bearing requests.
    if not ipaddress.ip_address(host).is_loopback:
        raise ValueError("hosted or non-loopback LLM endpoints are not permitted")
    authority = f"[{host}]" if ":" in host else host
    if parsed.port is not None and parsed.port == 0:
        raise ValueError("LLM endpoint port must be positive")
    return f"http://{authority}:{parsed.port or 11434}"


def strict_json(value: str | bytes) -> Any:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        output = {}
        for key, item in items:
            if key in output:
                raise ValueError("duplicate JSON field")
            output[key] = item
        return output

    def invalid_constant(_: str) -> Any:
        raise ValueError("non-finite JSON number")

    return json.loads(value, object_pairs_hook=pairs, parse_constant=invalid_constant)


class TransientProviderError(Exception):
    pass


class OllamaProvider:
    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        options: LLMOptions,
        license: str = "Apache-2.0",
        expected_digest: str | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self.endpoint = local_endpoint(endpoint)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model) or model.lower().endswith(
            (":cloud", "-cloud")
        ):
            raise ValueError("a local model tag is required")
        if expected_digest is not None and not re.fullmatch(
            r"(?:sha256:)?[0-9a-f]{64}", expected_digest
        ):
            raise ValueError("expected model digest must be SHA-256")
        self.model = model
        self.options = options
        self.license = license
        self.expected_digest = expected_digest.removeprefix("sha256:") if expected_digest else None
        self._transport = transport
        self._semaphore = asyncio.Semaphore(1)

    async def _json(
        self,
        client: httpx2.AsyncClient,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with client.stream(method, path, json=payload) as response:
            if response.status_code in {429, 500, 502, 503, 504}:
                raise TransientProviderError()
            if response.status_code == 404:
                raise LLMError("model_or_api_unavailable")
            if response.status_code != 200:
                raise LLMError("provider_request_rejected")
            body = bytearray()
            async for block in response.aiter_bytes(chunk_size=65536):
                if len(body) + len(block) > 512 * 1024:
                    raise LLMError("provider_response_too_large")
                body.extend(block)
        try:
            result = strict_json(bytes(body))
            if not isinstance(result, dict):
                raise ValueError("response must be an object")
            return result
        except (ValueError, UnicodeError) as exc:
            raise LLMError("provider_response_invalid") from exc

    async def _describe(self, client: httpx2.AsyncClient) -> tuple[LLMModelInfo, dict[str, Any]]:
        version = await self._json(client, "GET", "/api/version")
        tags = await self._json(client, "GET", "/api/tags")
        matches = [
            item
            for item in tags.get("models", [])
            if item.get("name") == self.model or item.get("model") == self.model
        ]
        if len(matches) != 1:
            raise LLMError("model_not_available")
        selected = matches[0]
        digest = str(selected.get("digest", "")).removeprefix("sha256:")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise LLMError("model_identity_unavailable")
        if self.expected_digest is not None and digest != self.expected_digest:
            raise LLMError("model_digest_mismatch")
        show = await self._json(client, "POST", "/api/show", {"model": self.model})
        if show.get("remote_host") or show.get("remote_model") or selected.get("remote_host"):
            raise LLMError("cloud_model_forbidden")
        if "completion" not in show.get("capabilities", []):
            raise LLMError("unsupported_model")
        details = show.get("details", {})
        metadata = show.get("model_info", {})
        architecture = metadata.get("general.architecture", details.get("family", ""))
        length = metadata.get(f"{architecture}.context_length")
        if not isinstance(length, int) or length < self.options.context_tokens:
            raise LLMError("model_context_unsupported")
        if not isinstance(version.get("version"), str) or not version["version"]:
            raise LLMError("runtime_identity_unavailable")
        license_text = show.get("license")
        if not isinstance(license_text, str) or not license_text.strip():
            raise LLMError("model_license_unavailable")
        info = LLMModelInfo(
            provider="ollama",
            endpoint=self.endpoint,
            model=self.model,
            digest=digest,
            runtime_version=version["version"],
            family=str(details.get("family", architecture)),
            parameter_size=str(details.get("parameter_size", "not_reported")),
            quantization=str(details.get("quantization_level", "not_reported")),
            context_length=length,
            license=self.license,
            license_sha256=checksum(license_text.encode()),
        )
        return info, show

    def _client(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            base_url=self.endpoint,
            trust_env=False,
            follow_redirects=False,
            timeout=self.options.timeout_seconds,
            transport=self._transport,
        )

    async def availability(self) -> LLMAvailability:
        try:
            async with (
                asyncio.timeout(self.options.availability_timeout_seconds),
                self._client() as client,
            ):
                info, _ = await self._describe(client)
            return LLMAvailability(
                status="available", configured_model=self.model, provider="ollama", model_info=info
            )
        except (
            LLMError,
            httpx2.HTTPError,
            TimeoutError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ) as exc:
            code = exc.code if isinstance(exc, LLMError) else "provider_unavailable"
            return LLMAvailability(
                status="unavailable",
                configured_model=self.model,
                provider="ollama",
                error_code=code,
            )

    async def generate(self, request: GenerationInput[Output]) -> GenerationResult[Output]:
        validate_context(request, self.options)
        limit = self.options.max_retries + 1
        if request.max_attempts is not None:
            if not 1 <= request.max_attempts <= 3:
                raise LLMError("generation_policy_invalid")
            limit = min(limit, request.max_attempts)
        started = perf_counter()
        attempts = 0
        last_code = "provider_unavailable"
        try:
            async with asyncio.timeout(self.options.timeout_seconds), self._semaphore:
                for attempts in range(1, limit + 1):
                    try:
                        async with self._client() as client:
                            info, show = await self._describe(client)
                            body: dict[str, Any] = {
                                "model": self.model,
                                "messages": [
                                    {"role": "system", "content": request.system},
                                    {"role": "user", "content": request.context},
                                ],
                                "format": request.json_schema,
                                "stream": False,
                                "options": self.options.parameters(),
                                "keep_alive": "5m",
                            }
                            if "thinking" in show.get("capabilities", []):
                                body["think"] = False
                            data = await self._json(client, "POST", "/api/chat", body)
                            current_tags = await self._json(client, "GET", "/api/tags")
                            current = [
                                entry
                                for entry in current_tags.get("models", [])
                                if entry.get("name") == self.model
                                or entry.get("model") == self.model
                            ]
                            if (
                                len(current) != 1
                                or str(current[0].get("digest", "")).removeprefix("sha256:")
                                != info.digest
                            ):
                                raise LLMError("model_changed_during_generation")
                        if data.get("model") != info.model or data.get("done") is not True:
                            raise LLMError("generation_identity_or_completion_invalid")
                        if data.get("done_reason") == "length":
                            raise LLMError("generation_truncated")
                        message = data.get("message", {})
                        if (
                            message.get("tool_calls")
                            or message.get("role") != "assistant"
                            or not isinstance(message.get("content"), str)
                        ):
                            raise LLMError("generation_message_invalid")
                        try:
                            output = request.output_type.model_validate(
                                strict_json(message["content"])
                            )
                        except (ValidationError, ValueError, TypeError) as exc:
                            raise LLMError("output_schema_invalid") from exc
                        try:
                            metrics = GenerationMetrics(
                                attempts=attempts,
                                elapsed_ms=(perf_counter() - started) * 1000,
                                prompt_tokens=data.get("prompt_eval_count"),
                                completion_tokens=data.get("eval_count"),
                                provider_total_duration_ns=data.get("total_duration"),
                                provider_load_duration_ns=data.get("load_duration"),
                            )
                        except ValidationError as exc:
                            raise LLMError("generation_metrics_invalid") from exc
                        return GenerationResult(output, info, metrics)
                    except (TransientProviderError, httpx2.TransportError):
                        last_code = "provider_unavailable"
                raise LLMError(last_code)
        except TimeoutError as exc:
            raise LLMError(
                "generation_timeout",
                attempts=max(attempts, 1),
                elapsed_ms=(perf_counter() - started) * 1000,
            ) from exc
        except LLMError as exc:
            raise LLMError(
                exc.code, attempts=max(attempts, 1), elapsed_ms=(perf_counter() - started) * 1000
            ) from exc
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise LLMError(
                "provider_response_invalid",
                attempts=max(attempts, 1),
                elapsed_ms=(perf_counter() - started) * 1000,
            ) from exc
