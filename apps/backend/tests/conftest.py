from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from mage_med_backend.config import Settings
from mage_med_backend.health import Connectivity
from mage_med_backend.main import create_app


class AvailableConnectivity:
    def verify(self) -> None:
        return None

    def close(self) -> None:
        return None


class UnavailableConnectivity:
    def verify(self) -> None:
        raise ConnectionError("test-only unavailable component")

    def close(self) -> None:
        return None


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        neo4j_password="test-only-password",
    )


@pytest.fixture
def app_factory(settings: Settings):
    def factory(connectivity: Connectivity | None = None) -> FastAPI:
        return create_app(
            settings,
            neo4j_connectivity=connectivity or AvailableConnectivity(),
        )

    return factory


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client(app_factory) -> AsyncIterator[AsyncClient]:
    app = app_factory()
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as test_client:
            yield test_client


@pytest.fixture(autouse=True)
def explicit_unit_auth_boundary(request, monkeypatch):
    """Existing domain/protocol tests isolate account auth; test_auth_api uses real accounts.

    This fixture is test-only and installs no application bypass or configuration.
    Legacy workflow credential/scope expectations remain exercised here; genuine
    account policy is independently covered by test_auth_api.
    """
    if request.node.path.name in {
        "test_auth_api.py",
        "test_operations.py",
        "test_graph_explorer.py",
    }:
        return
    import hmac
    from types import SimpleNamespace

    import mage_med_backend.main as composition
    from fastapi import HTTPException, Request

    async def unit_auth(http_request: Request):
        settings = http_request.app.state.settings
        if "/workflows" in http_request.url.path or "/runs" in http_request.url.path:
            if settings.harness_api_token is None:
                raise HTTPException(503, "harness authentication is not configured")
            expected = "Bearer " + settings.harness_api_token.get_secret_value()
            if not hmac.compare_digest(http_request.headers.get("authorization", ""), expected):
                raise HTTPException(
                    401, "unit credentials required", headers={"WWW-Authenticate": "Bearer"}
                )
            if settings.harness_actor_role != "research_reviewer":
                raise HTTPException(403, "unit reviewer required")
            patient = http_request.path_params.get("patient_id")
            if patient:
                from uuid import UUID

                allowed = settings.harness_allowed_patient_ids
                if allowed is not None and UUID(str(patient)) not in allowed:
                    raise HTTPException(403, "unit grant denied")
                if allowed is None:
                    synthetic = http_request.app.state.harness_service.patient_access_metadata(
                        UUID(str(patient))
                    )
                    if synthetic is False:
                        raise HTTPException(403, "unit synthetic grant denied")
        http_request.state.principal = SimpleNamespace(
            user_id=settings.harness_actor_id, role="Admin"
        )
        yield

    monkeypatch.setattr(composition, "api_authorize", unit_auth)


@pytest.fixture(autouse=True)
def explicit_runtime_tracking_opt_in(request, monkeypatch):
    """Domain tests keep MLflow isolated; dedicated operational tests enable actual writes."""
    if request.node.path.name != "test_operations.py":
        monkeypatch.setenv("MAGE_MED_RUNTIME_TRACKING_ENABLED", "false")
