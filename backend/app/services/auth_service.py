"""Business logic for frictionless guest sessions, user cache, and JWT upgrades."""

import uuid

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_guest_key,
    hash_ip,
    hash_password,
    is_valid_user_key,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import AuthTokenResponse, CachedUserProfile
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService


def _normalize_guest_key(value: str | None) -> str | None:
    """Strip and validate a candidate guest user_key, returning None if invalid."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped if is_valid_user_key(stripped) else None


class AuthService:
    """Orchestrates guest identity caching and optional username/password login."""

    def __init__(
        self,
        settings: Settings,
        user_repo: UserRepository,
        cache: CacheService,
        quota_service: QuotaService,
    ) -> None:
        self.settings = settings
        self.user_repo = user_repo
        self.cache = cache
        self.quota_service = quota_service

    async def resolve_identity(
        self,
        db: AsyncSession,
        *,
        bearer_token: str | None,
        candidate_guest_key: str | None,
        client_ip: str | None,
    ) -> tuple[CachedUserProfile, str | None]:
        """Resolve authenticated user or persistent guest; returns (profile, guest_cookie_to_set)."""
        token = bearer_token.strip() if bearer_token else None
        if token:
            claims = decode_access_token(token)
            user = await self.user_repo.get_by_user_key(db, claims["user_key"])
            if user is None or user.is_guest:
                raise UnauthorizedError("Account no longer exists.")
            return await self._get_or_cache_profile(db, user), None

        guest_key = _normalize_guest_key(candidate_guest_key) or generate_guest_key()
        user = await self.user_repo.get_by_user_key(db, guest_key)

        # Never auto-authenticate a password-protected account from an unauthenticated guest header/cookie.
        if user is not None and not user.is_guest:
            guest_key = generate_guest_key()
            user = None

        if user is None:
            user = await self.user_repo.create_guest(
                db,
                user_key=guest_key,
                ip_hash=hash_ip(client_ip) if client_ip else None,
            )
        else:
            await self.user_repo.touch_last_seen(db, user)

        return await self._get_or_cache_profile(db, user), guest_key

    async def register_user(
        self,
        db: AsyncSession,
        *,
        username: str,
        password: str,
        guest_key: str | None,
    ) -> AuthTokenResponse:
        """Register username/password and upgrade current guest session cleanly in-place."""
        if await self.user_repo.get_by_username(db, username) is not None:
            raise ConflictError("Username is already taken. Please choose another or sign in.")

        pw_hash = hash_password(password)
        clean_guest = _normalize_guest_key(guest_key)
        guest_user = await self.user_repo.get_by_user_key(db, clean_guest) if clean_guest else None

        if guest_user is not None and guest_user.is_guest:
            user = await self.user_repo.upgrade_guest_in_place(db, guest_user, username=username, password_hash=pw_hash)
            migrated_sources, _ = await self.user_repo.get_study_counts(db, user.user_key)
        else:
            user = await self.user_repo.create_registered(
                db,
                user_key=f"usr_{uuid.uuid4().hex}",
                username=username,
                password_hash=pw_hash,
            )
            migrated_sources = 0

        profile = await self._get_or_cache_profile(db, user, force_refresh=True)
        token = create_access_token(user_key=user.user_key, username=username)
        return AuthTokenResponse(access_token=token, migrated_sources=migrated_sources, profile=profile)

    async def login_user(
        self,
        db: AsyncSession,
        *,
        username: str,
        password: str,
        guest_key: str | None,
    ) -> AuthTokenResponse:
        """Verify credentials and merge any active guest study items & daily quota."""
        user = await self.user_repo.get_by_username(db, username)
        if user is None or not user.password_hash or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid username or password.")

        migrated = 0
        clean_guest = _normalize_guest_key(guest_key)
        if clean_guest and clean_guest != user.user_key:
            guest_user = await self.user_repo.get_by_user_key(db, clean_guest)
            if guest_user is not None and guest_user.is_guest:
                migrated = await self.user_repo.transfer_ownership(db, from_key=clean_guest, to_key=user.user_key)
                await self.quota_service.merge_usage(db, from_key=clean_guest, to_key=user.user_key)
                await self.cache.delete(CacheService.key("user", clean_guest))

        profile = await self._get_or_cache_profile(db, user, force_refresh=True)
        token = create_access_token(user_key=user.user_key, username=username)
        return AuthTokenResponse(access_token=token, migrated_sources=migrated, profile=profile)

    async def _get_or_cache_profile(
        self,
        db: AsyncSession,
        user: User,
        *,
        force_refresh: bool = False,
    ) -> CachedUserProfile:
        cache_key = CacheService.key("user", user.user_key)
        if not force_refresh:
            cached = await self.cache.get_json(cache_key)
            if cached is not None:
                try:
                    return CachedUserProfile.model_validate({**cached, "from_cache": True})
                except ValidationError:
                    await self.cache.delete(cache_key)

        sources, due_cards = await self.user_repo.get_study_counts(db, user.user_key)
        profile = CachedUserProfile(
            user_key=user.user_key,
            display_label=user.display_label,
            is_guest=user.is_guest,
            username=user.username,
            source_count=sources,
            flashcard_due_count=due_cards,
            from_cache=False,
        )
        await self.cache.set_json(cache_key, profile.model_dump(), ttl_seconds=self.settings.user_cache_ttl_seconds)
        return profile
