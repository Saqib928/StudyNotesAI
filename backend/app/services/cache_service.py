"""Focused Redis JSON cache and singleflight lock helper."""

import contextlib
import json
import logging
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.ai.hybrid_search import cosine_similarity

logger = logging.getLogger("studynote.cache")
KEY_PREFIX = "studynote:v1"


class CacheService:
    """Provides safe JSON response caching and singleflight concurrency locks."""

    def __init__(self, redis: Redis | None, default_ttl: int = 86400) -> None:
        self.redis = redis
        self.default_ttl = default_ttl

    @staticmethod
    def key(*parts: str) -> str:
        return ":".join((KEY_PREFIX, *parts))

    async def get_json(self, cache_key: str) -> dict[str, Any] | None:
        if self.redis is None:
            return None
        try:
            raw = await self.redis.get(cache_key)
            if not raw:
                return None
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except (RedisError, json.JSONDecodeError) as exc:
            logger.warning("cache_get_failed key=%s error=%s", cache_key, exc)
            return None

    async def set_json(self, cache_key: str, payload: dict[str, Any], ttl_seconds: int | None = None) -> None:
        if self.redis is None:
            return
        try:
            await self.redis.set(cache_key, json.dumps(payload), ex=ttl_seconds or self.default_ttl)
        except (RedisError, TypeError) as exc:
            logger.warning("cache_set_failed key=%s error=%s", cache_key, exc)

    async def delete(self, cache_key: str) -> None:
        if self.redis is None:
            return
        with contextlib.suppress(RedisError):
            await self.redis.delete(cache_key)

    async def acquire_lock(self, lock_key: str, ttl_seconds: int = 90) -> bool:
        if self.redis is None:
            return True
        try:
            return bool(await self.redis.set(lock_key, "1", ex=ttl_seconds, nx=True))
        except RedisError:
            return True

    async def release_lock(self, lock_key: str) -> None:
        await self.delete(lock_key)

    async def get_semantic_match(
        self,
        scope_key: str,
        query_embedding: list[float],
        *,
        similarity_threshold: float = 0.93,
    ) -> dict[str, Any] | None:
        """Layer 07 Semantic Cache: return cached payload if cosine similarity >= threshold."""
        if not query_embedding:
            return None
        bucket = await self.get_json(scope_key)
        if not bucket or not isinstance(bucket.get("entries"), list):
            return None

        best_score = 0.0
        best_payload: dict[str, Any] | None = None
        for entry in bucket["entries"]:
            emb = entry.get("embedding")
            payload = entry.get("payload")
            if not isinstance(emb, list) or not isinstance(payload, dict):
                continue
            sim = cosine_similarity(query_embedding, emb)
            if sim >= similarity_threshold and sim > best_score:
                best_score = sim
                best_payload = payload
        return best_payload

    async def store_semantic_entry(
        self,
        scope_key: str,
        query_embedding: list[float],
        payload: dict[str, Any],
        *,
        max_entries: int = 25,
    ) -> None:
        """Store query embedding + response payload in bounded per-source semantic cache bucket."""
        if not query_embedding:
            return
        bucket = await self.get_json(scope_key) or {"entries": []}
        entries = bucket.get("entries")
        if not isinstance(entries, list):
            entries = []
        entries.append({"embedding": query_embedding, "payload": payload})
        await self.set_json(scope_key, {"entries": entries[-max_entries:]})
