"""Isolated protocol/error tests only; MockTransport never satisfies LLM acceptance."""

import asyncio
import json

import httpx2
import pytest
from mage_med_generation.ollama import OllamaProvider, local_endpoint
from mage_med_generation.provider import GenerationInput, LLMError, LLMOptions
from pydantic import BaseModel, ConfigDict

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


class UnitOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str


def unit_request(context="explicit isolated synthetic unit input"):
    return GenerationInput(
        "unit-only policy", context, UnitOutput, UnitOutput.model_json_schema(), "unit-prompt-1"
    )


def handler(chat=None, *, missing=False, cloud=False):
    async def respond(request):
        if request.url.path == "/api/version":
            return httpx2.Response(200, json={"version": "unit-test-runtime"})
        if request.url.path == "/api/tags":
            return httpx2.Response(
                200,
                json={
                    "models": [] if missing else [{"name": "unit-test:local", "digest": "1" * 64}]
                },
            )
        if request.url.path == "/api/show":
            return httpx2.Response(
                200,
                json={
                    "license": "Apache License 2.0",
                    "capabilities": ["completion"],
                    "model_info": {"general.architecture": "unit", "unit.context_length": 32768},
                    "details": {
                        "family": "unit",
                        "parameter_size": "test",
                        "quantization_level": "test",
                    },
                    **({"remote_host": "https://example.com"} if cloud else {}),
                },
            )
        assert request.url.path == "/api/chat"
        if chat:
            return await chat(request)
        return httpx2.Response(200, json=response())

    return respond


def response(content='{"value":"synthetic test-only output"}', **changes):
    return {
        "model": "unit-test:local",
        "done": True,
        "done_reason": "stop",
        "message": {"role": "assistant", "content": content},
        "prompt_eval_count": 8,
        "eval_count": 9,
        "total_duration": 100,
        "load_duration": 10,
        **changes,
    }


def provider(responder, **options):
    return OllamaProvider(
        endpoint="http://127.0.0.1:11434",
        model="unit-test:local",
        options=LLMOptions(**options),
        transport=httpx2.MockTransport(responder),
    )


async def test_structured_generation_schema_parameters_and_actual_response_metadata():
    bodies = []

    async def chat(request):
        bodies.append(json.loads(request.content))
        return httpx2.Response(200, json=response())

    llm = provider(handler(chat))
    status = await llm.availability()
    assert status.status == "available" and status.model_info.digest == "1" * 64
    result = await llm.generate(unit_request())
    assert result.output.value == "synthetic test-only output"
    assert result.metrics.attempts == 1 and result.metrics.prompt_tokens == 8
    assert result.metrics.elapsed_ms > 0 and result.metrics.provider_total_duration_ns == 100
    body = bodies[0]
    assert body["format"] == UnitOutput.model_json_schema()
    assert body["stream"] is False and body["options"]["num_gpu"] == 0
    assert body["options"]["num_ctx"] == 16384 and "tools" not in body


async def test_transient_errors_retry_only_to_configured_limit():
    calls = 0

    async def chat(request):
        nonlocal calls
        calls += 1
        return httpx2.Response(503 if calls == 1 else 200, json={} if calls == 1 else response())

    result = await provider(handler(chat), max_retries=1).generate(unit_request())
    assert calls == 2 and result.metrics.attempts == 2
    calls = 0

    async def unavailable(request):
        nonlocal calls
        calls += 1
        return httpx2.Response(503, text="private untrusted server details")

    with pytest.raises(LLMError) as error:
        await provider(handler(unavailable), max_retries=1).generate(unit_request())
    assert error.value.code == "provider_unavailable" and calls == 2
    assert "private" not in str(error.value)


async def test_overall_timeout_covers_network_and_queue_wait():
    async def slow(request):
        await asyncio.sleep(0.1)
        return httpx2.Response(200, json=response())

    with pytest.raises(LLMError, match="generation_timeout") as error:
        await provider(handler(slow), timeout_seconds=0.02).generate(unit_request())
    assert error.value.elapsed_ms < 500


async def test_workflow_attempt_cap_prevents_provider_retry():
    from dataclasses import replace

    calls = 0

    async def unavailable(request):
        nonlocal calls
        calls += 1
        return httpx2.Response(503, json={})

    with pytest.raises(LLMError, match="provider_unavailable"):
        await provider(handler(unavailable), max_retries=2).generate(
            replace(unit_request(), max_attempts=1)
        )
    assert calls == 1


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (response("not-json private text"), "output_schema_invalid"),
        (response('{"value":"first","value":"second"}'), "output_schema_invalid"),
        (response('{"value":NaN}'), "output_schema_invalid"),
        (response('{"wrong":"field"}'), "output_schema_invalid"),
        (response(model="another-model"), "generation_identity_or_completion_invalid"),
        (response(done_reason="length"), "generation_truncated"),
        (
            response(message={"role": "assistant", "content": "{}", "tool_calls": [{}]}),
            "generation_message_invalid",
        ),
    ],
)
async def test_invalid_outputs_do_not_become_answers_or_trigger_semantic_retries(payload, code):
    calls = 0

    async def chat(request):
        nonlocal calls
        calls += 1
        return httpx2.Response(200, json=payload)

    with pytest.raises(LLMError) as error:
        await provider(handler(chat), max_retries=2).generate(unit_request())
    assert error.value.code == code and calls == 1
    assert "private" not in str(error.value)


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [({"missing": True}, "model_not_available"), ({"cloud": True}, "cloud_model_forbidden")],
)
async def test_availability_checks_missing_weights_and_cloud_model_before_generation(kwargs, code):
    llm = provider(handler(**kwargs))
    assert (await llm.availability()).error_code == code
    with pytest.raises(LLMError, match=code):
        await llm.generate(unit_request())


async def test_context_limit_precedes_all_transport_calls():
    async def forbidden(request):
        raise AssertionError("oversized context must not reach a provider")

    with pytest.raises(LLMError, match="context_limit_exceeded"):
        await provider(forbidden, max_input_bytes=1024).generate(unit_request("x" * 2000))


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://127.0.0.1",
        "http://example.com",
        "http://192.168.1.2",
        "http://localhost/path",
        "http://user:pass@localhost",
        "http://127.0.0.1?target=external",
    ],
)
async def test_patient_content_cannot_target_hosted_or_redirected_endpoints(endpoint):
    with pytest.raises(ValueError):
        local_endpoint(endpoint)
    assert local_endpoint("http://localhost:11434") == "http://127.0.0.1:11434"


async def test_oversized_provider_response_is_bounded():
    async def chat(request):
        return httpx2.Response(200, content=b"x" * (512 * 1024 + 1))

    with pytest.raises(LLMError, match="provider_response_too_large"):
        await provider(handler(chat)).generate(unit_request())


async def test_model_digest_change_during_generation_rejects_output():
    base = handler()
    tag_reads = 0

    async def changed(request):
        nonlocal tag_reads
        result = await base(request)
        if request.url.path == "/api/tags":
            tag_reads += 1
            if tag_reads == 2:
                return httpx2.Response(
                    200, json={"models": [{"name": "unit-test:local", "digest": "2" * 64}]}
                )
        return result

    with pytest.raises(LLMError, match="model_changed_during_generation"):
        await provider(changed).generate(unit_request())
    assert tag_reads == 2
