"""Repository handling Redis atomic counters and SQLite/Postgres daily_usage sync."""

import contextlib
import logging
from datetime import UTC, datetime

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import DailyUsage

logger = logging.getLogger("studynote.quota_repo")


class QuotaRepository:
    """Encapsulates atomic Redis rate-limit counters and durable SQL fallback."""

    def __init__(self, redis: Redis | None) -> None:
        self.redis = redis

    async def read_redis_int(self, key: str) -> int | None:
        if self.redis is None:
            return None
        try:
            raw = await self.redis.get(key)
            return int(raw) if raw is not None else None
        except (RedisError, ValueError) as exc:
            logger.warning("redis_read_int_failed key=%s error=%s", key, exc)
            return None

    async def atomic_incr_capped(
        self,
        key: str,
        *,
        limit: int,
        ttl_seconds: int | None = None,
        expire_at_unix: int | None = None,
        seed_value: int = 0,
    ) -> int | None:
        """Atomically increment counter; rollback via DECR if above limit. Returns None if Redis fails."""
        if self.redis is None:
            return None
        try:
            if seed_value > 0 and not await self.redis.exists(key):
                await self.redis.set(key, seed_value, exat=expire_at_unix, nx=True)

            count = await self.redis.incr(key)
            if count == 1:
                if expire_at_unix is not None:
                    await self.redis.expireat(key, expire_at_unix)
                elif ttl_seconds is not None:
                    await self.redis.expire(key, ttl_seconds)

            if count > limit:
                await self.redis.decr(key)
                return -1
            return count
        except RedisError as exc:
            logger.warning("redis_incr_failed key=%s error=%s", key, exc)
            return None

    async def decr_redis_counter(self, key: str) -> None:
        if self.redis is None:
            return
        with contextlib.suppress(RedisError):
            val = await self.redis.get(key)
            if val is not None and int(val) > 0:
                await self.redis.decr(key)

    async def set_redis_counter(self, key: str, value: int, expire_at_unix: int) -> None:
        if self.redis is None:
            return
        try:
            await self.redis.set(key, value, exat=expire_at_unix)
        except RedisError as exc:
            logger.warning("redis_set_counter_failed key=%s error=%s", key, exc)

    async def delete_redis_key(self, key: str) -> None:
        if self.redis is None:
            return
        with contextlib.suppress(RedisError):
            await self.redis.delete(key)

    async def read_db_count(self, db: AsyncSession, user_key: str, date_utc: str) -> int:
        stmt = select(DailyUsage.request_count).where(
            DailyUsage.user_key == user_key,
            DailyUsage.date_utc == date_utc,
        )
        val = (await db.execute(stmt)).scalar_one_or_none()
        return val if val is not None else 0

    async def upsert_db_count(self, db: AsyncSession, user_key: str, date_utc: str, count: int) -> None:
        stmt = select(DailyUsage).where(DailyUsage.user_key == user_key, DailyUsage.date_utc == date_utc)
        row = (await db.execute(stmt)).scalar_one_or_none()
        now = datetime.now(UTC)
        if row is None:
            db.add(DailyUsage(user_key=user_key, date_utc=date_utc, request_count=count, updated_at=now))
        else:
            row.request_count = count
            row.updated_at = now
        await db.commit()
