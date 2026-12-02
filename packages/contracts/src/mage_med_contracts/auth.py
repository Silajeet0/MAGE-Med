"""Local prototype authentication contracts; no public signup or caller roles."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

Role = Literal["Clinician", "Researcher", "Admin"]


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$")
    password: SecretStr = Field(min_length=12, max_length=256)


class Principal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    user_id: UUID
    username: str
    role: Role
    patient_ids: frozenset[UUID]


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class PermissionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role
    patient_ids: list[UUID] = Field(max_length=1000)
    disabled: bool = False


class AccessAudit(BaseModel):
    event_id: UUID
    timestamp: str
    request_id: str
    actor_sha256: str | None
    patient_sha256: str | None
    event: Literal[
        "access_granted",
        "access_denied",
        "login_success",
        "login_failed",
        "permissions_changed",
        "logout",
    ]


class AuditPage(BaseModel):
    items: list[AccessAudit]
    limit: int
    offset: int
