"""Health check endpoint verifying DB, Redis, and Gemini configuration readiness."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import build_response
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis_client import redis_manager
from app.schemas.common import ApiResponse, HealthStatus

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=ApiResponse[HealthStatus])
async def health_check(
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[HealthStatus]:
    """Report readiness across database, Redis cache/limiter, and AI configuration."""
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    redis_ok = await redis_manager.ping()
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

