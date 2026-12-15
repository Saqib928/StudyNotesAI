"""Async Redis connection manager with graceful degradation for local dev."""

import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings

logger = logging.getLogger("studynote.redis")


class RedisManager:
    """Manages a shared async Redis client lifecycle across FastAPI startup/shutdown."""

    def __init__(self) -> None:
        self.client: Redis | None = None

    async def connect(self, settings: Settings) -> None:
        """Connect to Redis and verify health, optionally allowing dev fallback."""
        client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
        )
        try:
            await client.ping()
            self.client = client
            logger.info("redis_connected url=%s", settings.redis_url)
        except (RedisError, OSError) as exc:
            await client.aclose()
            if settings.redis_required:
                logger.error("redis_required_connection_failed error=%s", exc)
                raise
            logger.warning("redis_unavailable_fallback_enabled error=%s", exc)
            self.client = None

    async def ping(self) -> bool:
        """Return True if Redis responds to PING."""
        if self.client is None:
            return False
        try:
            return bool(await self.client.ping())
        except (RedisError, OSError):
            return False

    async def close(self) -> None:
        """Close Redis connection pool gracefully on shutdown."""
        if self.client is not None:
            await self.client.aclose()
            self.client = None


redis_manager = RedisManager()

