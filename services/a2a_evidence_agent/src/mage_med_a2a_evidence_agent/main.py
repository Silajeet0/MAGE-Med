"""Start the independent local A2A process; no backend database settings needed."""

from urllib.parse import urlsplit

import uvicorn
from mage_med_agent_harness.a2a_protocol import endpoint
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from mage_med_a2a_evidence_agent.server import create_service


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MAGE_MED_", env_file=".env", extra="ignore")
    a2a_endpoint: str = "http://127.0.0.1:9001"
    a2a_signing_key: SecretStr | None = None
    a2a_timeout_seconds: float = Field(default=60, gt=0, le=180)

    @field_validator("a2a_endpoint")
    @classmethod
    def local_origin(cls, value: str) -> str:
        return endpoint(value)

    @field_validator("a2a_signing_key")
    @classmethod
    def private_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("A2A signing key requires at least 32 characters")
        return value


def main() -> None:
    settings = Settings()
    uvicorn.run(
        create_service(
            settings.a2a_endpoint,
            settings.a2a_signing_key,
            timeout_seconds=settings.a2a_timeout_seconds,
        ),
        host="127.0.0.1",
        port=int(urlsplit(settings.a2a_endpoint).port or 9001),
        access_log=False,
    )


if __name__ == "__main__":
    main()
