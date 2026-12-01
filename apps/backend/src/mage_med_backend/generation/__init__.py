"""Composition for local, source-grounded information synthesis."""

from mage_med_generation.ollama import OllamaProvider
from mage_med_generation.provider import LLMOptions

from mage_med_backend.config import Settings


def create_llm_provider(settings: Settings) -> OllamaProvider:
    return OllamaProvider(
        endpoint=settings.ollama_base_url,
        model=settings.llm_model,
        expected_digest=settings.llm_model_digest,
        license=settings.llm_model_license,
        options=LLMOptions(
            context_tokens=settings.llm_context_tokens,
            max_output_tokens=settings.llm_max_output_tokens,
            max_input_bytes=settings.llm_max_input_bytes,
            timeout_seconds=settings.llm_timeout_seconds,
            availability_timeout_seconds=settings.llm_availability_timeout_seconds,
            max_retries=settings.llm_max_retries,
            temperature=settings.llm_temperature,
            seed=settings.llm_seed,
            cpu_threads=settings.llm_cpu_threads,
        ),
    )
