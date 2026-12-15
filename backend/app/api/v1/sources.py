"""Lecture ingestion, library management, and semantic search endpoints."""

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStorePort
from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_cache_service,
    get_current_identity,
    get_gemini_client,
    get_quota_service,
    get_study_repo,
    get_vector_store,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import ErrorCode, PayloadTooLargeError
from app.repositories.study_repo import StudyRepository
from app.schemas.common import ApiResponse
from app.schemas.source import (
    IngestTextOrYouTubeRequest,
    SemanticSearchHit,
    SourceDetail,
    SourceSummary,
)
from app.services.cache_service import CacheService
from app.services.ingest_service import IngestService
from app.services.quota_service import QuotaService
from app.services.rag_service import RagService

router = APIRouter(prefix="/sources", tags=["Sources"])


def get_ingest_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
    gemini: GeminiClient = Depends(get_gemini_client),
    vector_store: VectorStorePort = Depends(get_vector_store),
    study_repo: StudyRepository = Depends(get_study_repo),
) -> IngestService:
    return IngestService(
        settings=settings,
        cache=cache,
        quota_service=quota_service,
        gemini=gemini,
        vector_store=vector_store,
        study_repo=study_repo,
    )


def get_search_rag_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
    gemini: GeminiClient = Depends(get_gemini_client),
    vector_store: VectorStorePort = Depends(get_vector_store),
    study_repo: StudyRepository = Depends(get_study_repo),
) -> RagService:
    return RagService(
        settings=settings,
        cache=cache,
        quota_service=quota_service,
        gemini=gemini,
        vector_store=vector_store,
        study_repo=study_repo,
    )


async def _read_bounded_upload(file: UploadFile, max_bytes: int, max_mb: int) -> bytes:
    """Stream upload in 64KB chunks to prevent OOM DoS on oversized PDFs."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLargeError(
                ErrorCode.PDF_TOO_LARGE,
                f"PDF exceeds maximum allowed size of {max_mb} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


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
    settings: Settings = Depends(get_settings),
    service: IngestService = Depends(get_ingest_service),
) -> ApiResponse[SourceDetail]:
    """Extract text + page numbers from uploaded PDF with bounded streaming and magic-byte guard."""
    file_bytes = await _read_bounded_upload(file, settings.max_pdf_bytes, settings.max_pdf_size_mb)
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


@router.get("/search", response_model=ApiResponse[list[SemanticSearchHit]])
async def semantic_search_sources(
    request: Request,
    q: str = Query(min_length=2, max_length=300),
    source_id: str | None = Query(default=None),
    limit: int = Query(default=8, ge=1, le=20),
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    rag_service: RagService = Depends(get_search_rag_service),
) -> ApiResponse[list[SemanticSearchHit]]:
    """Hybrid semantic + BM25 search across all user lectures with citations."""
    hits = await rag_service.semantic_search(
        db,
        user_key=identity.profile.user_key,
        query=q,
        source_id=source_id,
        top_k=limit,
    )
    return build_response(request, hits)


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
