"""Integration tests for health, persistent guest caching across reopen, and account upgrade."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_quota_service
from app.services.quota_service import QuotaService


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["database_ok"] is True
    assert body["data"]["redis_ok"] is True


@pytest.mark.asyncio
async def test_guest_cache_and_quota_persist_after_window_reopen(client: AsyncClient, db_session: AsyncSession) -> None:
    first = await client.get("/api/v1/auth/me")
    assert first.status_code == 200
    guest_key = first.json()["data"]["user_key"]
    assert first.json()["meta"]["quota"]["remaining"] == 40

    quota_service: QuotaService = client._transport.app.dependency_overrides[get_quota_service]()  # type: ignore[attr-defined]
    await quota_service.consume_ai_quota(db_session, user_key=guest_key, is_guest=True)
    await quota_service.consume_ai_quota(db_session, user_key=guest_key, is_guest=True)

    reopen = await client.get("/api/v1/auth/me", headers={"X-User-Key": guest_key})
    assert reopen.status_code == 200
    data = reopen.json()
    assert data["data"]["user_key"] == guest_key
    assert data["data"]["from_cache"] is True
    assert data["meta"]["quota"]["used"] == 2
    assert data["meta"]["quota"]["remaining"] == 38


@pytest.mark.asyncio
async def test_register_upgrades_guest_in_place_preserving_quota(client: AsyncClient, db_session: AsyncSession) -> None:
    guest_key = (await client.get("/api/v1/auth/me")).json()["data"]["user_key"]
    quota_service: QuotaService = client._transport.app.dependency_overrides[get_quota_service]()  # type: ignore[attr-defined]
    await quota_service.consume_ai_quota(db_session, user_key=guest_key, is_guest=True)

    reg = await client.post(
        "/api/v1/auth/register",
        headers={"X-User-Key": guest_key},
        json={"username": "alex_ai", "password": "strongpassword123"},
    )
    assert reg.status_code == 200
    reg_data = reg.json()
    assert reg_data["data"]["profile"]["is_guest"] is False
    assert reg_data["data"]["profile"]["user_key"] == guest_key
    assert reg_data["meta"]["quota"]["used"] == 1
    assert reg_data["meta"]["quota"]["remaining"] == 39

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {reg_data['data']['access_token']}"})
    assert me.status_code == 200
    assert me.json()["data"]["username"] == "alex_ai"

