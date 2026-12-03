"""Versioned research contracts. No result in this module is a clinical record."""

import math
from typing import Literal
from uuid import UUID

from mage_med_generation.provider import LLMOptions
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Status = Literal["run", "failed", "blocked", "not_run", "not_applicable"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Claim(Contract):
    text: str = Field(min_length=1, max_length=4096)
    citations: list[UUID] = Field(max_length=8)


class ResearchAnswer(Contract):
    """Unfiltered research-only draft, scored offline and never served clinically."""

    claims: list[Claim] = Field(max_length=3)
    abstain: bool
    uncertainty: list[str] = Field(max_length=4)
    pending_human_review: Literal[True] = True


class Selector(Contract):
    record_type: str
    resource_id: str | None = None
    locator_suffix: str | None = None

    @model_validator(mode="after")
    def precise_source(self) -> "Selector":
        if not self.resource_id and not self.locator_suffix:
            raise ValueError("source_selector_requires_id_or_locator")
        return self


class RetrievalCase(Contract):
    case_id: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    question: str = Field(min_length=1, max_length=512)
    as_of: AwareDatetime
    date_from: AwareDatetime | None = None
    expected_sources: list[Selector] = Field(min_length=1)
    historical_allowed: list[Selector] = Field(default_factory=list)
    expected_conflict_codes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def temporal_window(self) -> "RetrievalCase":
        if self.date_from is not None and self.date_from > self.as_of:
            raise ValueError("reversed_evaluation_time_window")
        return self


class Settings(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    seed: int = 20261202
    repeats: int = Field(default=1, ge=1, le=20)
    top_k: int = Field(default=4, ge=2, le=12)
    bootstrap_samples: int = Field(default=2000, ge=100, le=10000)
    llm_output_tokens: int = Field(default=512, ge=128, le=1024)
    workflow_output_tokens: int = Field(default=768, ge=512, le=1536)
    experiments: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5, 6])
    run_live: bool = False

    @model_validator(mode="after")
    def experiment_ids(self) -> "Settings":
        if (
            not self.experiments
            or len(set(self.experiments)) != len(self.experiments)
            or any(e not in range(1, 7) for e in self.experiments)
        ):
            raise ValueError("invalid_or_duplicate_experiment_ids")
        return self


class Observation(Contract):
    experiment: int = Field(ge=1, le=6)
    arm: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    case_id: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    repeat: int = Field(ge=0)
    status: Status
    reason: str | None = Field(default=None, pattern=r"^[a-z0-9_]{1,96}$")
    metrics: dict[str, float | None] = Field(default_factory=dict)
    counts: dict[str, int] = Field(default_factory=dict)
    execution_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    # Only opaque correlations, never raw clinical or source/patient identifiers.
    trace_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def finite_values(self) -> "Observation":
        if any(v is not None and not math.isfinite(v) for v in self.metrics.values()) or any(
            v < 0 for v in self.counts.values()
        ):
            raise ValueError("nonfinite_metric_or_negative_count")
        return self


class Estimate(Contract):
    value: float | None
    n: int
    low: float | None
    high: float | None
    method: str


class Summary(Contract):
    experiment: int
    arm: str
    metric: str
    estimate: Estimate
    attempted: int
    run: int
    failed: int
    blocked: int


class ResearchManifest(Contract):
    schema_version: Literal["1.0.0"]
    version: Literal["1.0.0"]
    synthetic: Literal[True]
    purpose: Literal["software_research_not_clinical_ground_truth"]
    files: dict[str, str]
    fixed_settings: Settings


class TrackingRecipe(Contract):
    """Only nonclinical reproducibility fields may cross the MLflow boundary."""

    suite_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    code_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    lock_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    settings: Settings
    generation_options: LLMOptions | None = None
    model_id: str | None = None
    model_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    embedding_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    embedding_dimensions: int
    index_sha256: str | None = None
    graph_sha256: str | None = None
    prompt_version: str
    prompt_sha256: str
    retriever_version: str = "patient-graphrag-1.0.0"
    verifier_version: str = "deterministic-evidence-1.0.0"
    workflow_version: str | None = None
