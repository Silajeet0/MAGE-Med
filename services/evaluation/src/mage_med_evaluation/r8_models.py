"""Additive R8 study contracts; historical v1 studies retain their schemas."""

import math
from typing import Any, Literal

from pydantic import AwareDatetime, Field, model_validator

from mage_med_evaluation.research_models import Contract, Selector, Status

EXPERIMENTS = tuple("ABCDEFG")


class StudySettings(Contract):
    version: Literal["r8-2.0.1", "r8-2.0.2"] = "r8-2.0.2"
    metric_version: Literal["ranked-source-2.0.1", "ranked-source-2.0.2"] = "ranked-source-2.0.2"
    seed: int = 20261204
    repeats: int = Field(default=1, ge=1, le=5)
    top_k: int = Field(default=4, ge=2, le=8)
    channel_limit: int = Field(default=12, ge=8, le=12)
    graph_limit: int = Field(default=100, ge=10, le=500)
    generation_tokens: int = Field(default=768, ge=256, le=1536)
    experiments: list[str] = Field(default_factory=lambda: list(EXPERIMENTS))
    run_live: bool = False

    @model_validator(mode="after")
    def valid_selection(self) -> "StudySettings":
        if not self.experiments or len(set(self.experiments)) != len(self.experiments):
            raise ValueError("empty_or_duplicate_experiments")
        if not set(self.experiments) <= set(EXPERIMENTS):
            raise ValueError("unknown_r8_experiment")
        return self


class ReferenceLabel(Contract):
    document: str
    quote: str = Field(min_length=10)
    rationale: str = Field(min_length=20)


class StudyCase(Contract):
    case_id: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    patient_scope: Literal["canonical_synthetic_chart"] = "canonical_synthetic_chart"
    split: Literal["development", "held_out_question"]
    query: str = Field(min_length=1, max_length=512)
    as_of: AwareDatetime
    date_from: AwareDatetime | None = None
    patient_sources: list[Selector]
    reference_sources: list[ReferenceLabel] = Field(default_factory=list)
    evidence_types: list[str]
    expected_behavior: str
    annotation_rationale: str
    temporal: bool = False
    knowledge: bool = False

    @model_validator(mode="after")
    def time_order(self) -> "StudyCase":
        if self.date_from and self.date_from > self.as_of:
            raise ValueError("reversed_annotation_window")
        return self


class StudyObservation(Contract):
    # New experiment namespace. The old 1..6 contract is not silently widened.
    experiment: str
    arm: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    case_id: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    repeat: int = Field(ge=0)
    status: Status
    reason: str | None = Field(default=None, pattern=r"^[a-z0-9_]{1,96}$")
    metrics: dict[str, float | None] = Field(default_factory=dict)
    counts: dict[str, int] = Field(default_factory=dict)
    execution_sha256: str | None = None
    trace_sha256: str | None = None
    metric_version: Literal["ranked-source-2.0.1", "ranked-source-2.0.2"] = "ranked-source-2.0.2"
    split: str = "software_fixture"
    cluster: str = "single_synthetic_chart"
    artifacts: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def experiment_namespace(self) -> "StudyObservation":
        if self.experiment not in EXPERIMENTS:
            raise ValueError("invalid_r8_experiment")
        if any(v is not None and not math.isfinite(v) for v in self.metrics.values()):
            raise ValueError("nonfinite_observation")
        if any(v < 0 for v in self.counts.values()):
            raise ValueError("negative_count")
        return self


class DraftClaim(Contract):
    evidence_type: Literal["patient", "reference"]
    text: str = Field(min_length=1, max_length=2048)
    citations: list[str] = Field(max_length=4)


class StudyDraft(Contract):
    claims: list[DraftClaim] = Field(max_length=3)
    abstain: bool
    uncertainty: list[str] = Field(max_length=4)
    pending_human_review: Literal[True] = True


class StudyManifest(Contract):
    version: Literal["2.0.1"] = "2.0.1"
    synthetic: Literal[True] = True
    contains_real_patient_data: Literal[False] = False
    files: dict[str, str]
    cases: list[StudyCase]
    annotation_method: str
    limitations: list[str]
    settings: StudySettings = Field(default_factory=StudySettings)
    metadata: dict[str, Any] = Field(default_factory=dict)


class StudyRecipe(Contract):
    version: Literal["r8-2.0.1", "r8-2.0.2"]
    metric_version: Literal["ranked-source-2.0.1", "ranked-source-2.0.2"]
    source_study_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    settings_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    code_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    lock_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_digest: str | None = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_version: Literal["r8-common-raw-source-draft-1.0.0"]
    embedding_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    graph_schema_versions: Literal[
        "0001_multi_tier_graph,0002_patient_projection,0003_reference_projection"
    ]
