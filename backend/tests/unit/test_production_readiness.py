"""Unit tests for production readiness guards and observability endpoint protection."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.mark.parametrize(
    "bad_secret",
    [
        "dev-insecure-change-me",
        "dev-secret-change-in-production-min-32-chars",
        "change-this-to-a-long-random-secret-in-production",
        "too-short-secret",
    ],
)
def test_production_rejects_weak_or_placeholder_jwt_secret(bad_secret: str) -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(app_env="production", jwt_secret_key=bad_secret)


def test_production_accepts_strong_jwt_secret() -> None:
    settings = Settings(
        app_env="production",
        jwt_secret_key="a9f3c2e7b1d44f8ab6e02c91d7a5e3f8c4b2d0a1e6f9c8b7d3a2f1e0c9b8a7d6",
    )
    assert settings.is_production is True


@pytest.mark.asyncio
async def test_observability_endpoint_is_hidden_without_admin_key_in_production() -> None:
    prod_settings = Settings(
        app_env="production",
        jwt_secret_key="a9f3c2e7b1d44f8ab6e02c91d7a5e3f8c4b2d0a1e6f9c8b7d3a2f1e0c9b8a7d6",
        observability_admin_key="",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: prod_settings
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        res = await client.get("/api/v1/health/observability")
        assert res.status_code == 404
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_observability_endpoint_requires_matching_admin_key_in_production() -> None:
    prod_settings = Settings(
        app_env="production",
        jwt_secret_key="a9f3c2e7b1d44f8ab6e02c91d7a5e3f8c4b2d0a1e6f9c8b7d3a2f1e0c9b8a7d6",
        observability_admin_key="obs-secret-key-xyz",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: prod_settings
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        missing = await client.get("/api/v1/health/observability")
        assert missing.status_code == 401

        wrong = await client.get("/api/v1/health/observability", headers={"X-Admin-Key": "wrong"})
        assert wrong.status_code == 401

        ok = await client.get("/api/v1/health/observability", headers={"X-Admin-Key": "obs-secret-key-xyz"})
        assert ok.status_code == 200
        assert "total_requests" in ok.json()["data"]
    app.dependency_overrides.clear()
