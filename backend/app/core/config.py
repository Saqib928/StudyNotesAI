"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings validated at startup via Pydantic."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "StudyNote AI"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Gemini AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_small_model: str = "gemini-2.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"

    # CrewAI YouTube Transcript Pipeline
    crewai_enabled: bool = True
    crewai_timeout_seconds: int = Field(default=45, ge=5, le=300)

    # Storage
    database_url: str = "sqlite+aiosqlite:///./data/studynote.db"
    redis_url: str = "redis://localhost:6379/0"
    redis_required: bool = False
    chroma_persist_dir: str = "./data/chroma"

    # Quotas, Caching & Ingestion Limits
    daily_ai_limit: int = Field(default=40, ge=1, le=10000)
    rpm_limit: int = Field(default=10, ge=1, le=600)
    cache_ttl_seconds: int = Field(default=86400, ge=60)
    transcript_cache_ttl_seconds: int = Field(default=604800, ge=60)
    user_cache_ttl_seconds: int = Field(default=86400, ge=60)
    max_pdf_size_mb: int = Field(default=10, ge=1, le=50)
    max_transcript_chars: int = Field(default=120000, ge=1000, le=500000)

    # Auth & Guest Persistence
    jwt_secret_key: str = "dev-secret-change-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=10080, ge=5)
    guest_cookie_name: str = "studynote_guest_id"
    guest_cookie_max_age_days: int = Field(default=30, ge=1, le=365)
    observability_admin_key: str = ""

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Fail fast if production runs with a weak or placeholder JWT secret."""
        if self.is_production:
            secret = self.jwt_secret_key.strip()
            lowered = secret.lower()
            is_placeholder = (
                lowered.startswith(("dev-secret", "dev-insecure", "change-me", "change-this"))
                or "change-me" in lowered
                or "change-this" in lowered
                or "change-in-production" in lowered
                or "placeholder" in lowered
            )
            if is_placeholder or len(secret) < 32:
                raise ValueError("JWT_SECRET_KEY must be a strong random string (>= 32 chars) in production.")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins cleanly."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def normalized_database_url(self) -> str:
        """Auto-upgrade postgres:// or postgresql:// URLs to asyncpg for SQLAlchemy asyncio."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def is_sqlite(self) -> bool:
        """Detect SQLite backend so driver-specific options stay isolated."""
        return self.normalized_database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        """Check whether the app is running in production mode."""
        return self.app_env.lower() == "production"

    @property
    def max_pdf_bytes(self) -> int:
        """Maximum uploaded PDF size in bytes."""
        return self.max_pdf_size_mb * 1024 * 1024

    def ensure_local_dirs(self) -> None:
        """Create local SQLite/Chroma data directories if missing."""
        if self.is_sqlite and ":///" in self.database_url and ":memory:" not in self.database_url:
            db_path = self.database_url.split(":///", 1)[1]
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.chroma_persist_dir).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance so env parsing happens once per process."""
    return Settings()

