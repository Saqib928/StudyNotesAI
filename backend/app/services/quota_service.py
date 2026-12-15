"""Business logic for daily 40/day quota, RPM burst protection, and usage merging."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import DailyQuotaExceededError, RpmRateLimitError
from app.core.security import hash_ip
from app.repositories.quota_repo import QuotaRepository
from app.schemas.common import QuotaInfo
from app.services.cache_service import CacheService


def _utc_today(now: datetime) -> str:
    return now.strftime("%Y-%m-%d")


def _next_midnight(now: datetime) -> datetime:
    tomorrow = now.date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=UTC)


def build_quota_info(*, used: int, limit: int, now: datetime | None = None) -> QuotaInfo:
    """Create QuotaInfo snapshot attached to API metadata and Quota Progress Bar."""
    current = now or datetime.now(UTC)
    remaining = max(0, limit - used)
    pct = round((remaining / limit) * 100.0, 1) if limit > 0 else 0.0
    reset_iso = _next_midnight(current).strftime("%Y-%m-%dT%H:%M:%SZ")
    return QuotaInfo(used=used, limit=limit, remaining=remaining, reset_at_utc=reset_iso, percentage_remaining=pct)


class QuotaService:
    """Enforces 40/day UTC cap and RPM limits using Redis with durable DB fallback."""

    def __init__(self, settings: Settings, repo: QuotaRepository) -> None:
        self.settings = settings
        self.repo = repo

    async def get_status(self, db: AsyncSession, user_key: str) -> QuotaInfo:
        now = datetime.now(UTC)
        date_str = _utc_today(now)
        redis_val = await self.repo.read_redis_int(CacheService.key("quota", user_key, date_str))
        used = redis_val if redis_val is not None else await self.repo.read_db_count(db, user_key, date_str)
        return build_quota_info(used=used, limit=self.settings.daily_ai_limit, now=now)

    async def consume_ai_quota(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None = None,
    ) -> QuotaInfo:
        now = datetime.now(UTC)
        date_str = _utc_today(now)
        midnight = _next_midnight(now)
        midnight_unix = int(midnight.timestamp())
        reset_iso = midnight.strftime("%Y-%m-%dT%H:%M:%SZ")
        limit = self.settings.daily_ai_limit

        # 1. Per-minute burst guard
        rpm_key = CacheService.key("rpm", user_key, now.strftime("%Y%m%d%H%M"))
        rpm_count = await self.repo.atomic_incr_capped(rpm_key, limit=self.settings.rpm_limit, ttl_seconds=65)
        if rpm_count == -1:
            raise RpmRateLimitError(retry_after_seconds=60 - now.second)

        # 2. Anti-storage-clear IP ceiling for guests
        if is_guest and client_ip:
            ip_key = CacheService.key("ip_quota", hash_ip(client_ip), date_str)
            ip_count = await self.repo.atomic_incr_capped(ip_key, limit=limit * 2, expire_at_unix=midnight_unix)
            if ip_count == -1:
                raise DailyQuotaExceededError(limit=limit, reset_at_utc=reset_iso)

        # 3. Daily user quota (Redis atomic, seeded from DB if Redis restarted mid-day)
        db_used = await self.repo.read_db_count(db, user_key, date_str)
        daily_key = CacheService.key("quota", user_key, date_str)
        redis_count = await self.repo.atomic_incr_capped(
            daily_key,
            limit=limit,
            expire_at_unix=midnight_unix,
            seed_value=db_used,
        )
        if redis_count == -1:
            raise DailyQuotaExceededError(limit=limit, reset_at_utc=reset_iso)

        if redis_count is not None:
            await self.repo.upsert_db_count(db, user_key, date_str, redis_count)
            return build_quota_info(used=redis_count, limit=limit, now=now)

        # 4. Pure DB fallback when Redis is unavailable
        if db_used >= limit:
            raise DailyQuotaExceededError(limit=limit, reset_at_utc=reset_iso)
        new_count = db_used + 1
        await self.repo.upsert_db_count(db, user_key, date_str, new_count)
        return build_quota_info(used=new_count, limit=limit, now=now)

    async def refund_ai_quota(self, db: AsyncSession, *, user_key: str) -> None:
        """Roll back 1 daily quota unit if an upstream Gemini call fails with 502/503."""
        now = datetime.now(UTC)
        date_str = _utc_today(now)
        daily_key = CacheService.key("quota", user_key, date_str)
        await self.repo.decr_redis_counter(daily_key)
        db_used = await self.repo.read_db_count(db, user_key, date_str)
        if db_used > 0:
            await self.repo.upsert_db_count(db, user_key, date_str, db_used - 1)

    async def merge_usage(self, db: AsyncSession, *, from_key: str, to_key: str) -> None:
        if from_key == to_key:
            return
        now = datetime.now(UTC)
        date_str = _utc_today(now)
        from_count = await self.repo.read_db_count(db, from_key, date_str)
        if from_count <= 0:
            return

        to_count = await self.repo.read_db_count(db, to_key, date_str)
        merged = min(self.settings.daily_ai_limit, to_count + from_count)
        midnight_unix = int(_next_midnight(now).timestamp())

        await self.repo.upsert_db_count(db, to_key, date_str, merged)
        await self.repo.upsert_db_count(db, from_key, date_str, 0)
        await self.repo.set_redis_counter(CacheService.key("quota", to_key, date_str), merged, midnight_unix)
        await self.repo.delete_redis_key(CacheService.key("quota", from_key, date_str))

