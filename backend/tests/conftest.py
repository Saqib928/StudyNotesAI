"""Shared pytest fixtures: in-memory async SQLite, FakeRedis, and isolated FastAPI client."""

from collections.abc import AsyncGenerator

import fakeredis.aioredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.dependencies import get_cache_service, get_quota_service
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import create_app
from app.repositories.quota_repo import QuotaRepository
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite+aiosqlite:///:memory:",
        redis_required=False,
        daily_ai_limit=40,
        rpm_limit=10,
        jwt_secret_key="test-secret-key-minimum-thirty-two-bytes",
        gemini_api_key="test-gemini-key",
    )


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", connect_args={"check_same_thread": False})
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def fake_redis():
    server = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield server
    await server.aclose()


@pytest_asyncio.fixture
async def client(test_settings: Settings, db_session: AsyncSession, fake_redis) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    async def override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_cache_service] = lambda: CacheService(redis=fake_redis)
    app.dependency_overrides[get_quota_service] = lambda: QuotaService(
        settings=test_settings,
        repo=QuotaRepository(redis=fake_redis),
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as async_client:
        yield async_client
    app.dependency_overrides.clear()

