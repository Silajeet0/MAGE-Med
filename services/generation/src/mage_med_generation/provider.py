"""Provider-independent typed structured-generation boundary."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeVar

from mage_med_contracts.generation import GenerationMetrics, LLMAvailability, LLMModelInfo
from pydantic import BaseModel, ConfigDict, Field

Output = TypeVar("Output", bound=BaseModel)


def canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def checksum(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class LLMError(RuntimeError):
    """Safe error metadata only; never include provider bodies, prompts or validation values."""

    def __init__(self, code: str, *, attempts: int = 0, elapsed_ms: float = 0) -> None:
        super().__init__(code)
        self.code = code
        self.attempts = attempts
        self.elapsed_ms = elapsed_ms


class LLMOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    context_tokens: int = Field(default=16384, ge=2048, le=65536)
    max_output_tokens: int = Field(default=1536, ge=128, le=4096)
    max_input_bytes: int = Field(default=24576, ge=1024, le=131072)
    timeout_seconds: float = Field(default=180, gt=0, le=600)
    availability_timeout_seconds: float = Field(default=3, gt=0, le=30)
    max_retries: int = Field(default=1, ge=0, le=2)
    temperature: float = Field(default=0, ge=0, le=1, allow_inf_nan=False)
    seed: int = Field(default=42, ge=0, le=2147483647)
    cpu_threads: int = Field(default=2, ge=1, le=16)

    def parameters(self) -> dict[str, int | float]:
        return {
            "num_ctx": self.context_tokens,
            "num_predict": self.max_output_tokens,
            "temperature": self.temperature,
            "seed": self.seed,
            "num_thread": self.cpu_threads,
            "num_gpu": 0,
        }


@dataclass(frozen=True)
class GenerationInput(Generic[Output]):
    system: str
    context: str
    output_type: type[Output]
    json_schema: dict[str, Any]
    prompt_version: str
    max_attempts: int | None = None


@dataclass(frozen=True)
class GenerationResult(Generic[Output]):
    output: Output
    model_info: LLMModelInfo
    metrics: GenerationMetrics


class LLMProvider(Protocol):
    options: LLMOptions

    async def availability(self) -> LLMAvailability: ...

    async def generate(self, request: GenerationInput[Output]) -> GenerationResult[Output]: ...


def validate_context(request: GenerationInput[Output], options: LLMOptions) -> int:
    messages = [
        {"role": "system", "content": request.system},
        {"role": "user", "content": request.context},
    ]
    size = len(canonical({"messages": messages, "format": request.json_schema}))
    # No tokenizer API is assumed. One UTF-8 byte per token plus template reserve
    # is deliberately conservative; actual token counts are retained from inference.
    if (
        size > options.max_input_bytes
        or size + options.max_output_tokens + 512 > options.context_tokens
    ):
        raise LLMError("context_limit_exceeded")
    return size
