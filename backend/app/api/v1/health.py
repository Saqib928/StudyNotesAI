"""Health check endpoint verifying DB, Redis, and Gemini configuration readiness."""

import hmac

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.observability import observability_store
from app.api.dependencies import build_response, get_cache_service
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import NotFoundError, UnauthorizedError
from app.schemas.common import ApiResponse, HealthStatus
from app.services.cache_service import CacheService

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=ApiResponse[HealthStatus])
async def health_check(
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
) -> ApiResponse[HealthStatus]:
    """Report readiness across database, Redis cache/limiter, and AI configuration."""
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    redis_ok = False
    if cache.redis is not None:
        try:
            redis_ok = bool(await cache.redis.ping())
        except Exception:
            redis_ok = False
    redis_mode = "connected" if redis_ok else ("unavailable" if settings.redis_required else "db_fallback")
    overall = "ok" if db_ok and (redis_ok or not settings.redis_required) else "degraded"

    payload = HealthStatus(
        status=overall,
        environment=settings.app_env,
        database_ok=db_ok,
        redis_ok=redis_ok,
        redis_mode=redis_mode,
        gemini_configured=bool(settings.gemini_api_key and "your_gemini_api_key" not in settings.gemini_api_key),
        crewai_enabled=settings.crewai_enabled,
    )
    return build_response(request, payload)


@router.get("/observability", response_model=ApiResponse[dict[str, object]])
async def observability_summary(
    request: Request,
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, object]]:
    """Layer 08 Observability: open in dev/test; requires X-Admin-Key (or hidden 404) in production."""
    if settings.is_production:
        expected = settings.observability_admin_key.strip()
        if not expected:
            raise NotFoundError("Observability endpoint is disabled in production.")
        if not x_admin_key or not hmac.compare_digest(x_admin_key, expected):
            raise UnauthorizedError("Invalid or missing X-Admin-Key header.")
    return build_response(request, observability_store.summary())

