"""Unit tests for QuotaService (Redis atomic cap, RPM burst limit, DB fallback)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DailyQuotaExceededError, RpmRateLimitError
from app.repositories.quota_repo import QuotaRepository
from app.services.quota_service import QuotaService


@pytest.mark.asyncio
async def test_daily_quota_enforces_exact_cap(db_session: AsyncSession, fake_redis) -> None:
    settings = Settings(daily_ai_limit=3, rpm_limit=50, database_url="sqlite+aiosqlite:///:memory:")
    service = QuotaService(settings=settings, repo=QuotaRepository(redis=fake_redis))

    for used in (1, 2, 3):
        info = await service.consume_ai_quota(db_session, user_key="guest_abc12345", is_guest=True, client_ip="127.0.0.1")
        assert info.used == used
        assert info.remaining == 3 - used

    with pytest.raises(DailyQuotaExceededError) as exc:
        await service.consume_ai_quota(db_session, user_key="guest_abc12345", is_guest=True, client_ip="127.0.0.1")
    assert exc.value.status_code == 429

    status = await service.get_status(db_session, "guest_abc12345")
    assert status.used == 3
    assert status.remaining == 0


@pytest.mark.asyncio
async def test_rpm_burst_guard_protects_daily_quota(db_session: AsyncSession, fake_redis) -> None:
    settings = Settings(daily_ai_limit=40, rpm_limit=2, database_url="sqlite+aiosqlite:///:memory:")
    service = QuotaService(settings=settings, repo=QuotaRepository(redis=fake_redis))

    await service.consume_ai_quota(db_session, user_key="usr_12345678", is_guest=False)
    await service.consume_ai_quota(db_session, user_key="usr_12345678", is_guest=False)

    with pytest.raises(RpmRateLimitError):
        await service.consume_ai_quota(db_session, user_key="usr_12345678", is_guest=False)

    status = await service.get_status(db_session, "usr_12345678")
    assert status.used == 2


@pytest.mark.asyncio
async def test_db_fallback_works_without_redis(db_session: AsyncSession) -> None:
    settings = Settings(daily_ai_limit=2, rpm_limit=10, database_url="sqlite+aiosqlite:///:memory:")
    service = QuotaService(settings=settings, repo=QuotaRepository(redis=None))

    assert (await service.consume_ai_quota(db_session, user_key="guest_offline1", is_guest=True)).remaining == 1
    assert (await service.consume_ai_quota(db_session, user_key="guest_offline1", is_guest=True)).remaining == 0

    with pytest.raises(DailyQuotaExceededError):
        await service.consume_ai_quota(db_session, user_key="guest_offline1", is_guest=True)


@pytest.mark.asyncio
async def test_refund_restores_quota_after_upstream_failure(db_session: AsyncSession, fake_redis) -> None:
    settings = Settings(daily_ai_limit=10, rpm_limit=10, database_url="sqlite+aiosqlite:///:memory:")
    service = QuotaService(settings=settings, repo=QuotaRepository(redis=fake_redis))

    after_consume = await service.consume_ai_quota(db_session, user_key="guest_refund12", is_guest=True)
    assert after_consume.used == 1
    await service.refund_ai_quota(db_session, user_key="guest_refund12")

    after_refund = await service.get_status(db_session, "guest_refund12")
    assert after_refund.used == 0
    assert after_refund.remaining == 10

