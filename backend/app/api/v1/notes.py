"""Study notes generation, mode-aware retrieval, and Markdown export endpoints."""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_cache_service,
    get_current_identity,
    get_gemini_client,
    get_quota_service,
    get_study_repo,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.repositories.study_repo import StudyRepository
from app.schemas.common import ApiResponse
from app.schemas.note import GenerateNotesRequest, StudyNoteResponse
from app.services.cache_service import CacheService
from app.services.notes_service import NotesService
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/notes", tags=["Study Notes"])


def get_notes_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
    gemini: GeminiClient = Depends(get_gemini_client),
    study_repo: StudyRepository = Depends(get_study_repo),
) -> NotesService:
    return NotesService(
        settings=settings,
        cache=cache,
        quota_service=quota_service,
        gemini=gemini,
        study_repo=study_repo,
    )


@router.post("/generate", response_model=ApiResponse[StudyNoteResponse])
async def generate_notes(
    payload: GenerateNotesRequest,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: NotesService = Depends(get_notes_service),
) -> ApiResponse[StudyNoteResponse]:
    """Generate structured handwritten study notes (cached hits cost 0 quota)."""
    note, quota, cached = await service.generate_notes(
        db,
        user_key=identity.profile.user_key,
        is_guest=identity.profile.is_guest,
        client_ip=identity.client_ip,
        source_id=payload.source_id,
        exam_mode=payload.exam_mode,
        force_regenerate=payload.force_regenerate,
    )
    return build_response(request, note, quota=quota, cached=cached)


@router.get("/{source_id}", response_model=ApiResponse[StudyNoteResponse])
async def get_notes(
    source_id: str,
    request: Request,
    exam_mode: str | None = Query(default=None),
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: NotesService = Depends(get_notes_service),
) -> ApiResponse[StudyNoteResponse]:
    """Fetch saved study notes for a lecture, optionally filtered by exam_mode."""
    note = await service.get_notes(
        db,
        user_key=identity.profile.user_key,
        source_id=source_id,
        exam_mode=exam_mode,
    )
    return build_response(request, note)


@router.get("/{source_id}/export")
async def export_markdown(
    source_id: str,
    exam_mode: str | None = Query(default=None),
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: NotesService = Depends(get_notes_service),
) -> PlainTextResponse:
    """Download portable Markdown (.md) study notes."""
    note = await service.get_notes(
        db,
        user_key=identity.profile.user_key,
        source_id=source_id,
        exam_mode=exam_mode,
    )
    md = service.to_markdown(note.notes)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="studynote-{source_id[:8]}.md"'},
    )
