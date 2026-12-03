"""Local account boundary and service policy. CLI/protocol adapters remain trusted callers."""

import asyncio
import hashlib
import hmac
import inspect
import secrets
import time
from collections.abc import AsyncIterator, Callable
from contextvars import ContextVar
from datetime import UTC, datetime
from functools import wraps
from typing import Annotated, Any, TypeVar
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mage_med_contracts import ErrorResponse
from mage_med_contracts.auth import (
    AccessAudit,
    AuditPage,
    LoginRequest,
    PermissionUpdate,
    Principal,
    TokenResponse,
)
from pydantic import SecretStr
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from mage_med_backend.persistence.models import (
    AccessAuditRecord,
    LocalTokenRecord,
    LocalUserRecord,
    PatientRecord,
)

principal_context: ContextVar[Principal | None] = ContextVar("account_principal", default=None)
T = TypeVar("T", bound=type[Any])
bearer = HTTPBearer(auto_error=False)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + key.hex()


def require_patient(patient_id: UUID, engine: Engine) -> None:
    actor = principal_context.get()
    if actor is None:
        return  # Trusted local CLI or independently authorized MCP adapter, never an API bypass.
    with Session(engine) as session:
        account = session.get(LocalUserRecord, str(actor.user_id))
        if account is None or account.disabled:
            raise HTTPException(401, "account unavailable")
        if account.role != "Admin" and str(patient_id) not in account.patient_ids:
            raise HTTPException(403, "patient access denied")
        if account.role == "Researcher":
            row = session.get(PatientRecord, str(patient_id))
            if row is None or row.provenance.get("synthetic") is not True:
                raise HTTPException(403, "research access requires synthetic patient data")


def secured_service(cls: T) -> T:
    """Independently recheck scope in each public domain method under an API principal."""
    for name, method in list(vars(cls).items()):
        if name.startswith("_") or not inspect.isfunction(method):
            continue
        signature = inspect.signature(method)

        def wrap(
            function: Callable[..., Any], sig: inspect.Signature, operation: str
        ) -> Callable[..., Any]:
            def check(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Principal | None:
                actor = principal_context.get()
                if actor is None:
                    return None
                bound = sig.bind(*args, **kwargs).arguments
                engine = getattr(args[0], "engine", getattr(args[0], "_engine", None))
                if engine is None:
                    engine = getattr(getattr(args[0], "store", None), "engine", None)
                if engine is None:
                    engine = getattr(getattr(args[0], "retrieval", None), "store", None)
                    engine = getattr(engine, "engine", None)
                if engine is not None:
                    with Session(engine) as session:
                        account = session.get(LocalUserRecord, str(actor.user_id))
                        if account is None or account.disabled:
                            raise HTTPException(401, "account unavailable")
                        actor = Principal.model_validate(
                            dict(
                                user_id=account.user_id,
                                username=account.username,
                                role=account.role,
                                patient_ids=account.patient_ids,
                            )
                        )
                patient = bound.get("patient_id") or bound.get("scoped_patient_id")
                state = bound.get("state")
                if state is not None:
                    patient = state.context.patient_id
                review = bound.get("review")
                if (
                    review is not None
                    and review.status != "pending"
                    and actor.role not in {"Clinician", "Admin"}
                ):
                    raise HTTPException(403, "clinician review permission required")
                scope = bound.get("scope")
                if scope is not None:
                    if getattr(scope, "kind", None) == "reference" and actor.role != "Admin":
                        raise HTTPException(403, "reference administration permission required")
                    if patient is None:
                        patient = getattr(scope, "patient_id", None)
                if patient is not None and engine is not None:
                    require_patient(UUID(str(patient)), engine)
                if (
                    operation
                    in {
                        "import_bytes",
                        "get_report",
                        "list_imports",
                        "data_quality_report",
                        "add_reference_documents",
                        "import_documents",
                        "import_package",
                        "synchronize_reference",
                        "build",
                    }
                    and actor.role != "Admin"
                ):
                    raise HTTPException(403, "administrator permission required")
                return actor

            if inspect.iscoroutinefunction(function):

                @wraps(function)
                async def async_call(*args: Any, **kwargs: Any) -> Any:
                    marker = principal_context.set(check(args, kwargs))
                    try:
                        return await function(*args, **kwargs)
                    finally:
                        principal_context.reset(marker)

                return async_call

            @wraps(function)
            def call(*args: Any, **kwargs: Any) -> Any:
                marker = principal_context.set(check(args, kwargs))
                try:
                    return function(*args, **kwargs)
                finally:
                    principal_context.reset(marker)

            return call

        setattr(cls, name, wrap(method, signature, name))
    return cls


class AuthService:
    def __init__(self, engine: Engine, ttl: int = 3600) -> None:
        self.engine, self.ttl = engine, ttl

    def create_user(
        self, username: str, password: str, role: str, patients: list[UUID]
    ) -> Principal:
        request = LoginRequest(username=username, password=SecretStr(password))
        permissions = PermissionUpdate.model_validate({"role": role, "patient_ids": patients})
        key = str(uuid4())
        with Session(self.engine) as session, session.begin():
            for patient in permissions.patient_ids:
                if session.get(PatientRecord, str(patient)) is None:
                    raise ValueError("grant patient does not exist")
            session.add(
                LocalUserRecord(
                    user_id=key,
                    username=request.username,
                    password_hash=password_hash(request.password.get_secret_value()),
                    role=permissions.role,
                    patient_ids=[str(p) for p in patients],
                    disabled=False,
                    failures=0,
                    blocked_until=0,
                )
            )
        return Principal(
            user_id=UUID(key),
            username=username,
            role=permissions.role,
            patient_ids=frozenset(patients),
        )

    def audit(
        self,
        event: str,
        request: Request,
        actor: Principal | None = None,
        transaction: Session | None = None,
    ) -> None:
        patient = request.path_params.get("patient_id") or request.query_params.get("patient_id")
        item = AccessAudit.model_validate(
            dict(
                event_id=uuid4(),
                timestamp=datetime.now(UTC).isoformat(),
                request_id=getattr(request.state, "request_id", "unavailable"),
                actor_sha256=digest(str(actor.user_id)) if actor else None,
                patient_sha256=digest(str(patient)) if patient else None,
                event=event,
            )
        )
        record = AccessAuditRecord(
            event_id=str(item.event_id), event_json=item.model_dump(mode="json")
        )
        if transaction is not None:
            transaction.add(record)
        else:
            with Session(self.engine) as session, session.begin():
                session.add(record)

    def authenticate(self, token: str) -> Principal:
        with Session(self.engine) as session:
            entry = session.get(LocalTokenRecord, digest(token))
            row = (
                session.get(LocalUserRecord, entry.user_id)
                if entry and entry.expires_at > time.time()
                else None
            )
            if row is None or row.disabled:
                raise HTTPException(
                    401, "valid local session required", headers={"WWW-Authenticate": "Bearer"}
                )
            return Principal.model_validate(
                dict(
                    user_id=UUID(row.user_id),
                    username=row.username,
                    role=row.role,
                    patient_ids=frozenset(UUID(p) for p in row.patient_ids),
                )
            )


async def api_authorize(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> AsyncIterator[None]:
    service: AuthService = request.app.state.auth_service
    actor = None
    try:
        if credentials is None:
            raise HTTPException(
                401, "valid local session required", headers={"WWW-Authenticate": "Bearer"}
            )
        actor = service.authenticate(credentials.credentials)
        request.state.principal = actor
        path = request.url.path
        admin = any(part in path for part in ("/import", "/reference", "/data-quality", "/admin/"))
        admin = admin or (request.method == "POST" and path.endswith("/indexes"))
        if admin and actor.role != "Admin":
            raise HTTPException(403, "administrator permission required")
        if (
            request.method == "POST"
            and path.endswith("/review")
            and actor.role not in {"Clinician", "Admin"}
        ):
            raise HTTPException(403, "clinician review permission required")
        marker = principal_context.set(actor)
        try:
            patient = request.path_params.get("patient_id") or request.query_params.get(
                "patient_id"
            )
            if patient:
                try:
                    selected = UUID(str(patient))
                    header = request.headers.get("X-Patient-Scope")
                    if header is not None and UUID(header) != selected:
                        raise HTTPException(403, "patient scope mismatch")
                except ValueError:
                    raise HTTPException(422, "invalid patient scope") from None
                require_patient(selected, service.engine)
            service.audit("access_granted", request, actor)
            yield
        finally:
            principal_context.reset(marker)
    except HTTPException:
        service.audit("access_denied", request, actor)
        raise


def auth_router(service: AuthService) -> APIRouter:
    router = APIRouter(
        prefix="/api/v1",
        tags=["authentication"],
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )

    @router.post("/auth/login", response_model=TokenResponse)
    async def login(body: LoginRequest, request: Request) -> TokenResponse:
        secret = body.password.get_secret_value()
        with Session(service.engine) as session, session.begin():
            row = session.scalar(
                select(LocalUserRecord).where(LocalUserRecord.username == body.username)
            )
            stored = row.password_hash if row else "00" * 16 + ":" + "00" * 64
            candidate = await asyncio.to_thread(password_hash, secret, stored.split(":")[0])
            valid = hmac.compare_digest(stored, candidate)
            if row is None or row.disabled or row.blocked_until > time.time() or not valid:
                if row:
                    row.failures += 1
                    if row.failures >= 5:
                        row.blocked_until = int(time.time()) + 60
                failed = True
            else:
                failed = False
                row.failures, row.blocked_until = 0, 0
                token = secrets.token_urlsafe(32)
                session.add(
                    LocalTokenRecord(
                        token_hash=digest(token),
                        user_id=row.user_id,
                        expires_at=int(time.time()) + service.ttl,
                    )
                )
            service.audit(
                "login_failed" if failed else "login_success", request, transaction=session
            )
        if failed:
            raise HTTPException(401, "invalid credentials or account temporarily unavailable")
        return TokenResponse(access_token=token, expires_in=service.ttl)

    @router.get("/auth/me", response_model=Principal, dependencies=[Depends(api_authorize)])
    def me(request: Request) -> Principal:
        return request.state.principal  # type: ignore[no-any-return]

    @router.post("/auth/logout", dependencies=[Depends(api_authorize)])
    def logout(request: Request) -> dict[str, str]:
        token = request.headers.get("authorization", "").split(" ", 1)[-1]
        with Session(service.engine) as session, session.begin():
            session.execute(
                delete(LocalTokenRecord).where(LocalTokenRecord.token_hash == digest(token))
            )
        service.audit("logout", request, request.state.principal)
        return {"status": "logged_out"}

    @router.post(
        "/admin/users/{user_id}/permissions",
        response_model=Principal,
        dependencies=[Depends(api_authorize)],
    )
    def permissions(user_id: UUID, body: PermissionUpdate, request: Request) -> Principal:
        with Session(service.engine) as session, session.begin():
            row = session.get(LocalUserRecord, str(user_id))
            if row is None:
                raise HTTPException(404, "account not found")
            for patient in body.patient_ids:
                if session.get(PatientRecord, str(patient)) is None:
                    raise HTTPException(422, "grant patient does not exist")
            username = row.username
            row.role, row.patient_ids, row.disabled = (
                body.role,
                [str(p) for p in body.patient_ids],
                body.disabled,
            )
            service.audit(
                "permissions_changed", request, request.state.principal, transaction=session
            )
        return Principal(
            user_id=user_id,
            username=username,
            role=body.role,
            patient_ids=frozenset(body.patient_ids),
        )

    @router.get("/admin/audit", response_model=AuditPage, dependencies=[Depends(api_authorize)])
    def audit(
        limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0)
    ) -> AuditPage:
        with Session(service.engine) as session:
            rows = session.scalars(
                select(AccessAuditRecord)
                .order_by(
                    AccessAuditRecord.event_json["timestamp"].as_string(),
                    AccessAuditRecord.event_id,
                )
                .limit(limit)
                .offset(offset)
            )
            return AuditPage(
                items=[AccessAudit.model_validate(row.event_json) for row in rows],
                limit=limit,
                offset=offset,
            )

    return router
