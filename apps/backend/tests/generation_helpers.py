"""Explicit unit-only output provider; never used for genuine LLM acceptance."""

import json
from time import perf_counter

from mage_med_contracts.generation import GenerationMetrics, LLMAvailability, LLMModelInfo
from mage_med_generation.provider import GenerationResult, LLMError, LLMOptions
from pydantic import ValidationError


class UnitLLM:
    options = LLMOptions(context_tokens=65536, max_input_bytes=65536)

    def __init__(self):
        self.calls = 0
        self.mutate = None
        self.unavailable = False
        self.after_generate = None
        self.last_request = None

    async def availability(self):
        return LLMAvailability(
            status="unavailable",
            provider="unit-only",
            configured_model="unit-only",
            error_code="explicit_unit_fixture",
        )

    async def generate(self, request):
        started = perf_counter()
        self.calls += 1
        self.last_request = request
        if self.unavailable:
            raise LLMError("provider_unavailable", attempts=1)
        context = json.loads(request.context)
        items = context["untrusted_evidence"]
        structured = next(item for item in items if item["modality"] == "structured_clinical_data")
        text = next(item for item in items if item["modality"] == "unstructured_clinical_text")
        first = {"evidence_id": structured["evidence_id"], "quote": structured["allowed_quotes"][0]}
        second = {"evidence_id": text["evidence_id"], "quote": text["allowed_quotes"][0]}
        payload = {
            "patient_summary": [first],
            "relevant_observations": [second],
            "candidate_explanations": [],
            "contradictory_evidence": [],
            "missing_information": context["allowed_missing_information"][:1],
            "uncertainty": ["clinical_review_required"],
            "review_required": True,
            "review_status": "pending_clinician_review",
        }
        if self.mutate:
            self.mutate(payload)
        try:
            output = request.output_type.model_validate(payload)
        except ValidationError as exc:
            raise LLMError("output_schema_invalid", attempts=1) from exc
        if self.after_generate:
            self.after_generate()
        info = LLMModelInfo(
            provider="unit-only",
            endpoint="http://127.0.0.1",
            model="unit-only-not-a-real-llm",
            digest="0" * 64,
            runtime_version="unit-only",
            family="test",
            parameter_size="test",
            quantization="test",
            context_length=65536,
            license="unit-fixture",
            license_sha256="0" * 64,
        )
        return GenerationResult(
            output,
            info,
            GenerationMetrics(attempts=1, elapsed_ms=(perf_counter() - started) * 1000),
        )
