"""Authentication and cached user profile DTO schemas."""

from pydantic import BaseModel, Field, field_validator


class AuthCredentialsRequest(BaseModel):
    """Username and password payload for signup or login."""

    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip().lower()


class CachedUserProfile(BaseModel):
    """Cached guest or registered user summary returned on startup and /auth/me."""

    user_key: str
    display_label: str
    is_guest: bool
    username: str | None = None
    source_count: int = 0
    flashcard_due_count: int = 0
    from_cache: bool = False


class AuthTokenResponse(BaseModel):
    """Bearer JWT response returned after register or login."""

    access_token: str
    token_type: str = "bearer"
    migrated_sources: int = 0
    profile: CachedUserProfile

