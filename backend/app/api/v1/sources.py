"""Lecture ingestion and library management endpoints."""

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStore
from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_cache_service,
    get_current_identity,
    get_quota_service,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.common import ApiResponse
from app.schemas.source import IngestTextOrYouTubeRequest, SourceDetail, SourceSummary
from app.services.cache_service import CacheService
from app.services.ingest_service import IngestService
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/sources", tags=["Sources"])


def get_ingest_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
) -> IngestService:
    return IngestService(
        settings=settings,
        cache=cache,
        quota_service=quota_service,
        gemini=GeminiClient(settings),
        vector_store=VectorStore(settings),
    )


@router.post("/ingest", response_model=ApiResponse[SourceDetail])
async def ingest_youtube_or_text(
    payload: IngestTextOrYouTubeRequest,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: IngestService = Depends(get_ingest_service),
) -> ApiResponse[SourceDetail]:
    """Ingest YouTube lecture (via CrewAI) or pasted text with SHA-256 deduplication."""
    detail, quota, cached = await service.ingest_youtube_or_text(
        db,
        user_key=identity.profile.user_key,
        is_guest=identity.profile.is_guest,
        client_ip=identity.client_ip,
        source_type=payload.source_type,
        youtube_url=payload.youtube_url,
        raw_text=payload.raw_text,
        title=payload.title,
        subject=payload.subject,
    )
    return build_response(request, detail, quota=quota, cached=cached)


@router.post("/ingest-pdf", response_model=ApiResponse[SourceDetail])
async def ingest_pdf(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    subject: str = Form(default="General Study"),
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: IngestService = Depends(get_ingest_service),
) -> ApiResponse[SourceDetail]:
    """Extract text + page numbers from uploaded PDF and index into ChromaDB."""
    file_bytes = await file.read()
    detail, quota, cached = await service.ingest_pdf(
        db,
        user_key=identity.profile.user_key,
        is_guest=identity.profile.is_guest,
        client_ip=identity.client_ip,
        filename=file.filename or "lecture.pdf",
        file_bytes=file_bytes,
        title=title,
        subject=subject,
    )
    return build_response(request, detail, quota=quota, cached=cached)


@router.get("", response_model=ApiResponse[list[SourceSummary]])
async def list_sources(
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: IngestService = Depends(get_ingest_service),
) -> ApiResponse[list[SourceSummary]]:
    """List all saved lectures for the current guest or registered user."""
    sources = await service.list_sources(db, identity.profile.user_key)
    return build_response(request, sources)


@router.delete("/{source_id}", response_model=ApiResponse[dict[str, str]])
async def delete_source(
    source_id: str,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: IngestService = Depends(get_ingest_service),
) -> ApiResponse[dict[str, str]]:
    """Delete a lecture, its database records, and its ChromaDB vectors."""
    await service.delete_source(db, user_key=identity.profile.user_key, source_id=source_id)
    return build_response(request, {"deleted_id": source_id})
