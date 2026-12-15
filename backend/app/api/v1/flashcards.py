"""Flashcards generation and SM-2 spaced repetition review endpoints."""

from fastapi import APIRouter, Depends, Query, Request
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
from app.core.database import get_db
from app.repositories.study_repo import StudyRepository
from app.schemas.common import ApiResponse
from app.schemas.flashcard import (
    FlashcardResponse,
    GenerateFlashcardsRequest,
    ReviewFlashcardRequest,
)
from app.services.cache_service import CacheService
from app.services.flashcard_service import FlashcardService
from app.services.quota_service import QuotaService

router = APIRouter(prefix="/flashcards", tags=["Flashcards"])


def get_flashcard_service(
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
    gemini: GeminiClient = Depends(get_gemini_client),
    study_repo: StudyRepository = Depends(get_study_repo),
) -> FlashcardService:
    return FlashcardService(
        cache=cache,
        quota_service=quota_service,
        gemini=gemini,
        study_repo=study_repo,
    )


@router.post("/generate", response_model=ApiResponse[list[FlashcardResponse]])
async def generate_flashcards(
    payload: GenerateFlashcardsRequest,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: FlashcardService = Depends(get_flashcard_service),
) -> ApiResponse[list[FlashcardResponse]]:
    """Generate Q&A flashcards for a lecture (cached hits cost 0 quota)."""
    cards, quota, cached = await service.generate_deck(
        db,
        user_key=identity.profile.user_key,
        is_guest=identity.profile.is_guest,
        client_ip=identity.client_ip,
        source_id=payload.source_id,
        count=payload.count,
    )
    return build_response(request, cards, quota=quota, cached=cached)


@router.get("/due", response_model=ApiResponse[list[FlashcardResponse]])
async def list_due_flashcards(
    request: Request,
    source_id: str | None = Query(default=None),
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: FlashcardService = Depends(get_flashcard_service),
) -> ApiResponse[list[FlashcardResponse]]:
    """Return Due Today SM-2 review queue."""
    cards = await service.list_due(db, user_key=identity.profile.user_key, source_id=source_id)
    return build_response(request, cards)


@router.get("/{source_id}", response_model=ApiResponse[list[FlashcardResponse]])
async def list_source_flashcards(
    source_id: str,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: FlashcardService = Depends(get_flashcard_service),
) -> ApiResponse[list[FlashcardResponse]]:
    """List all flashcards for a specific lecture."""
    cards = await service.list_by_source(db, user_key=identity.profile.user_key, source_id=source_id)
    return build_response(request, cards)


@router.post("/{card_id}/review", response_model=ApiResponse[FlashcardResponse])
async def review_flashcard(
    card_id: str,
    payload: ReviewFlashcardRequest,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: FlashcardService = Depends(get_flashcard_service),
) -> ApiResponse[FlashcardResponse]:
    """Rate recall (Again/Hard/Good/Easy) and update SM-2 next_review_at."""
    updated = await service.review_card(
        db,
        user_key=identity.profile.user_key,
        card_id=card_id,
        rating=payload.rating,
    )
    return build_response(request, updated)
