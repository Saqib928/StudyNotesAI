"""FastAPI dependency providers for identity, singleton AI clients, services, and envelopes."""

from dataclasses import dataclass
from typing import TypeVar

from fastapi import Depends, Header, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import ChromaVectorStore, VectorStorePort
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.redis_client import redis_manager
from app.repositories.quota_repo import QuotaRepository
from app.repositories.study_repo import StudyRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import CachedUserProfile
from app.schemas.common import ApiResponse, QuotaInfo, ResponseMeta
from app.services.auth_service import AuthService
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService

T = TypeVar("T")


@dataclass
class RequestIdentity:
    """Resolved actor (authenticated user or persistent guest) and client IP."""

    profile: CachedUserProfile
    client_ip: str | None


def get_cache_service(settings: Settings = Depends(get_settings)) -> CacheService:
    return CacheService(redis=redis_manager.client, default_ttl=settings.cache_ttl_seconds)


def get_quota_service(settings: Settings = Depends(get_settings)) -> QuotaService:
    return QuotaService(settings=settings, repo=QuotaRepository(redis=redis_manager.client))


def get_study_repo() -> StudyRepository:
    return StudyRepository()


def get_gemini_client(request: Request, settings: Settings = Depends(get_settings)) -> GeminiClient:
    """Return lifespan singleton GeminiClient instead of re-instantiating per request."""
    client = getattr(request.app.state, "gemini_client", None)
    if client is None:
        client = GeminiClient(settings)
        request.app.state.gemini_client = client
    return client


def get_vector_store(request: Request, settings: Settings = Depends(get_settings)) -> VectorStorePort:
    """Return lifespan singleton VectorStore instead of opening ChromaDB per request."""
    store = getattr(request.app.state, "vector_store", None)
    if store is None:
        store = ChromaVectorStore(settings)
        request.app.state.vector_store = store
    return store


def get_auth_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
) -> AuthService:
    return AuthService(settings=settings, user_repo=UserRepository(), cache=cache, quota_service=quota_service)


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    return parts[1].strip() or None if len(parts) == 2 and parts[0].lower() == "bearer" else None


def _get_client_ip(request: Request) -> str | None:
    """Resolve real client IP behind reverse proxies (Render, Railway, Nginx)."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip
    return request.client.host if request.client else None


def _set_guest_cookie(response: Response, guest_key: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.guest_cookie_name,
        value=guest_key,
        max_age=settings.guest_cookie_max_age_days * 86400,
        httponly=True,
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
        path="/",
    )


async def get_current_identity(
    request: Request,
    response: Response,
    authorization: str | None = Header(default=None),
    x_user_key: str | None = Header(default=None, alias="X-User-Key"),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> RequestIdentity:
    """Resolve JWT user or persistent guest from header/cookie and refresh guest cookie."""
    candidate_guest = x_user_key or request.cookies.get(settings.guest_cookie_name)
    client_ip = _get_client_ip(request)

    profile, guest_to_set = await auth_service.resolve_identity(
        db,
        bearer_token=_extract_bearer(authorization),
        candidate_guest_key=candidate_guest,
        client_ip=client_ip,
    )
    if guest_to_set:
        _set_guest_cookie(response, guest_to_set, settings)

    return RequestIdentity(profile=profile, client_ip=client_ip)


def build_response(
    request: Request,
    data: T,
    *,
    quota: QuotaInfo | None = None,
    cached: bool = False,
) -> ApiResponse[T]:
    """Wrap any endpoint result inside the standardized ApiResponse envelope."""
    request_id = getattr(request.state, "request_id", "unknown")
    trace_meta = getattr(request.state, "rag_trace_meta", None) or {}
    return ApiResponse(
        success=True,
        data=data,
        meta=ResponseMeta(
            request_id=request_id,
            cached=cached,
            quota=quota,
            cache_type=trace_meta.get("cache_type"),
            model_tier=trace_meta.get("model_tier"),
            latency_ms=trace_meta.get("latency_ms"),
        ),
    )
