"""Async SQLAlchemy 2.0 engine, session lifecycle, and declarative Base."""

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy ORM models."""


def create_engine_from_settings() -> AsyncEngine:
    """Build SQLAlchemy async engine compatible with both SQLite and Postgres."""
    settings = get_settings()
    settings.ensure_local_dirs()

    connect_args: dict[str, object] = {}
    if settings.is_sqlite:
        connect_args["check_same_thread"] = False

    return create_async_engine(
        settings.normalized_database_url,
        echo=False,
        future=True,
        connect_args=connect_args,
    )


engine: AsyncEngine = create_engine_from_settings()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Create database tables and idempotent full-text lexical indexes (safe for dev & existing DBs)."""
    from app.models import study, user  # noqa: F401
    from app.models.study import PG_TSV_INDEX_SQL, SQLITE_FTS_STATEMENTS

    async with engine.begin() as conn:
        if conn.dialect.name == "sqlite":
            fts_existed = (
                await conn.execute(
                    text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_chunks_fts'")
                )
            ).first() is not None
            await conn.run_sync(Base.metadata.create_all)
            if not fts_existed:
                for stmt in SQLITE_FTS_STATEMENTS:
                    await conn.execute(text(stmt))
                await conn.execute(text("INSERT INTO source_chunks_fts(source_chunks_fts) VALUES('rebuild')"))
        else:
            await conn.run_sync(Base.metadata.create_all)
            if conn.dialect.name == "postgresql":
                await conn.execute(text(PG_TSV_INDEX_SQL))


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session per request with clean rollback handling."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

