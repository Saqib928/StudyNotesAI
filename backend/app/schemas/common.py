"""Standardized API envelope, quota bar metadata, and health response schemas."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class QuotaInfo(BaseModel):
    """Real-time daily AI quota snapshot driving the frontend progress bar."""

    used: int = Field(ge=0)
    limit: int = Field(ge=1)
    remaining: int = Field(ge=0)
    reset_at_utc: str
    percentage_remaining: float = Field(ge=0.0, le=100.0)


class ResponseMeta(BaseModel):
    """Metadata attached to every successful API response."""

    request_id: str
    cached: bool = False
    quota: QuotaInfo | None = None
    cache_type: str | None = None
    model_tier: str | None = None
    latency_ms: float | None = None


class ApiResponse(BaseModel, Generic[T]):
    """Consistent success envelope for all /api/v1 endpoints."""

    success: bool = True
    data: T
    meta: ResponseMeta


class HealthStatus(BaseModel):
    """Service readiness payload for /api/v1/health."""

    status: str
    environment: str
    database_ok: bool
    redis_ok: bool
    redis_mode: str
    gemini_configured: bool
    crewai_enabled: bool
    details: dict[str, Any] = Field(default_factory=dict)

