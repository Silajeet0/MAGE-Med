"""Typed environment configuration for the backend."""

from functools import lru_cache
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated runtime settings loaded from `MAGE_MED_` variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="MAGE_MED_",
        extra="ignore",
        case_sensitive=False,
    )

    auth_token_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    api_max_body_bytes: int = Field(default=12 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)

    environment: Literal["development", "test", "ci", "production"] = "development"
    runtime_tracking_enabled: bool = True
    runtime_mlflow_database: Path = Path("var/mlflow/workflows.db")
    runtime_mlflow_artifacts: Path = Path("var/mlflow/artifacts")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    database_url: str = "sqlite:///./var/mage_med.db"
    fhir_max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    clinical_text_import_root: Path | None = None
    clinical_text_max_upload_bytes: int = Field(
        default=2 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024
    )
    clinical_text_max_note_bytes: int = Field(default=256 * 1024, ge=256, le=5 * 1024 * 1024)
    clinical_text_max_notes: int = Field(default=1000, ge=1, le=10_000)
    clinical_text_chunk_characters: int = Field(default=1000, ge=100, le=10_000)
    clinical_text_chunk_overlap: int = Field(default=100, ge=0, le=1000)
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = "mage-med-local"
    neo4j_database: str = "neo4j"
    neo4j_timeout_seconds: float = Field(default=3.0, gt=0.0, le=30.0)
    embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_model_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    embedding_model_license: str = "Apache-2.0"
    embedding_dimensions: int = Field(default=384, ge=1, le=4096)
    embedding_max_sequence_tokens: int = Field(default=256, ge=8, le=8192)
    embedding_cache_root: Path = Path("var/embedding_models")
    embedding_index_root: Path = Path("var/embedding_indexes")
    embedding_batch_size: int = Field(default=16, ge=1, le=128)
    embedding_cpu_threads: int = Field(default=2, ge=1, le=32)
    embedding_max_sources: int = Field(default=2048, ge=1, le=4096)
    retrieval_max_records: int = Field(default=2048, ge=1, le=10000)
    retrieval_graph_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    # Explicit public-corpus read authorization; no wildcard or patient data.
    reference_allowed_corpora: set[str] = Field(
        default_factory=lambda: {"medlineplus-diabetes@1.0.0"}
    )
    ollama_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen2.5:0.5b"
    llm_model_digest: str | None = None
    llm_model_license: str = "Apache-2.0"
    llm_context_tokens: int = Field(default=16384, ge=2048, le=65536)
    llm_max_output_tokens: int = Field(default=1536, ge=128, le=4096)
    llm_max_input_bytes: int = Field(default=24576, ge=1024, le=131072)
    llm_timeout_seconds: float = Field(default=180, gt=0, le=600)
    llm_availability_timeout_seconds: float = Field(default=3, gt=0, le=30)
    llm_max_retries: int = Field(default=1, ge=0, le=2)
    llm_temperature: float = Field(default=0, ge=0, le=1)
    llm_seed: int = Field(default=42, ge=0, le=2147483647)
    llm_cpu_threads: int = Field(default=2, ge=1, le=16)
    llm_max_evidence: int = Field(default=4, ge=2, le=12)
    harness_api_token: SecretStr | None = None
    harness_actor_id: str = Field(
        default="local-research-reviewer", pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$"
    )
    harness_actor_role: Literal["research_reviewer", "observer"] = "research_reviewer"
    # Absent means synthetic patients only; an explicit empty grant denies all patients.
    harness_allowed_patient_ids: set[UUID] | None = None
    harness_max_steps: int = Field(default=16, ge=1, le=64)
    harness_max_tool_calls: int = Field(default=8, ge=0, le=32)
    harness_max_tokens: int = Field(default=4096, ge=0, le=16384)
    harness_timeout_seconds: float = Field(default=30, gt=0, le=600)
    harness_step_timeout_seconds: float = Field(default=5, gt=0, le=180)
    harness_retry_limit: int = Field(default=1, ge=0, le=3)
    clinical_workflow_max_steps: int = Field(default=24, ge=18, le=64)
    clinical_workflow_max_tool_calls: int = Field(default=8, ge=7, le=32)
    clinical_workflow_max_tokens: int = Field(default=16384, ge=0, le=16384)
    clinical_workflow_timeout_seconds: float = Field(default=600, gt=0, le=600)
    clinical_workflow_step_timeout_seconds: float = Field(default=180, gt=0, le=180)
    clinical_synthesis_max_evidence: int = Field(default=2, ge=2, le=12)
    mcp_endpoint: str = "http://127.0.0.1:8000/mcp"
    mcp_signing_key: SecretStr | None = None
    mcp_timeout_seconds: float = Field(default=30, gt=0, le=180)
    a2a_endpoint: str = "http://127.0.0.1:9001"
    a2a_signing_key: SecretStr | None = None
    a2a_timeout_seconds: float = Field(default=60, gt=0, le=180)

    @field_validator("a2a_endpoint")
    @classmethod
    def validate_a2a_endpoint(cls, value: str) -> str:
        from mage_med_agent_harness.a2a_protocol import endpoint

        return endpoint(value)

    @field_validator("mcp_signing_key", "a2a_signing_key")
    @classmethod
    def validate_mcp_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("MCP signing key must contain at least 32 characters")
        return value

    @field_validator("mcp_endpoint")
    @classmethod
    def validate_mcp_endpoint(cls, value: str) -> str:
        from mage_med_mcp.security import local_endpoint

        return local_endpoint(value)

    @field_validator("harness_api_token")
    @classmethod
    def validate_harness_token(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("local harness token must contain at least 32 characters")
        return value

    @field_validator("llm_model_digest", mode="before")
    @classmethod
    def empty_optional_digest(cls, value: object) -> object:
        return None if value == "" else value


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide immutable settings instance."""

    return Settings()
