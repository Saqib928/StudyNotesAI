"""FastAPI application factory, lifecycle singletons, middleware, and error handlers."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import ChromaVectorStore
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import init_db
from app.core.errors import register_exception_handlers
from app.core.middleware import register_middleware
from app.core.redis_client import redis_manager


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize DB schema, Redis pool, and singleton AI/vector clients."""
    settings = get_settings()
    settings.ensure_local_dirs()
    await init_db()
    await redis_manager.connect(settings)
    app.state.gemini_client = GeminiClient(settings)
    app.state.vector_store = ChromaVectorStore(settings)
    yield
    await redis_manager.close()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()
    _configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    register_middleware(app)
    register_exception_handlers(app)

    origins = settings.cors_origins_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    app.include_router(api_v1_router)
    return app


app = create_app()
