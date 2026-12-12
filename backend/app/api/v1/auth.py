"""Authentication routes: /auth/me (guest cache restore), /auth/register, /auth/login."""

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_auth_service,
    get_current_identity,
    get_quota_service,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.auth import AuthCredentialsRequest, AuthTokenResponse, CachedUserProfile
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/me", response_model=ApiResponse[CachedUserProfile])
async def get_me(
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    quota_service: QuotaService = Depends(get_quota_service),
) -> ApiResponse[CachedUserProfile]:
    """Restore cached guest/user profile and live daily remaining requests."""
    quota = await quota_service.get_status(db, identity.profile.user_key)
    return build_response(request, identity.profile, quota=quota, cached=identity.profile.from_cache)


@router.post("/register", response_model=ApiResponse[AuthTokenResponse])
async def register(
    payload: AuthCredentialsRequest,
    request: Request,
    x_user_key: str | None = Header(default=None, alias="X-User-Key"),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
    quota_service: QuotaService = Depends(get_quota_service),
) -> ApiResponse[AuthTokenResponse]:
    """Create account and upgrade active guest session seamlessly."""
    guest_key = x_user_key or request.cookies.get(settings.guest_cookie_name)
    auth_result = await auth_service.register_user(
        db,
        username=payload.username,
        password=payload.password,
        guest_key=guest_key,
    )
    quota = await quota_service.get_status(db, auth_result.profile.user_key)
    return build_response(request, auth_result, quota=quota)


@router.post("/login", response_model=ApiResponse[AuthTokenResponse])
async def login(
    payload: AuthCredentialsRequest,
    request: Request,
    x_user_key: str | None = Header(default=None, alias="X-User-Key"),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
    quota_service: QuotaService = Depends(get_quota_service),
) -> ApiResponse[AuthTokenResponse]:
    """Sign in and attach any current guest study data."""
    guest_key = x_user_key or request.cookies.get(settings.guest_cookie_name)
    auth_result = await auth_service.login_user(
        db,
        username=payload.username,
        password=payload.password,
        guest_key=guest_key,
    )
    quota = await quota_service.get_status(db, auth_result.profile.user_key)
    return build_response(request, auth_result, quota=quota)

