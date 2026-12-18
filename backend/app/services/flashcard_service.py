"""Flashcard generation and deterministic SM-2 spaced repetition scheduling."""

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.prompts import FLASHCARDS_SYSTEM_INSTRUCTION, build_flashcards_prompt
from app.ai.sm2 import ReviewRating, calculate_sm2
from app.core.errors import NotFoundError
from app.models.study import Flashcard
from app.repositories.study_repo import StudyRepository
from app.schemas.common import QuotaInfo
from app.schemas.flashcard import FlashcardResponse
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService


class _GeneratedCard(BaseModel):
    question: str = Field(min_length=3, max_length=800)
    answer: str = Field(min_length=3, max_length=1500)
    citation_label: str = Field(default="", max_length=64)


class _GeneratedDeck(BaseModel):
    cards: list[_GeneratedCard] = Field(min_length=1, max_length=20)


class FlashcardService:
    """Generates Q&A flashcards and schedules reviews using SM-2."""

    def __init__(
        self,
        cache: CacheService,
        quota_service: QuotaService,
        gemini: GeminiClient,
        study_repo: StudyRepository | None = None,
    ) -> None:
        self.cache = cache
        self.quota_service = quota_service
        self.gemini = gemini
        self.study_repo = study_repo or StudyRepository()

    async def generate_deck(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        source_id: str,
        count: int,
    ) -> tuple[list[FlashcardResponse], QuotaInfo, bool]:
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")

        existing = await self.study_repo.list_flashcards(db, source_id=source_id, user_key=user_key)
        if existing:
            quota = await self.quota_service.get_status(db, user_key)
            return [self._to_response(c) for c in existing], quota, True

        cache_key = CacheService.key("cards", source.content_hash, str(count))
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            deck = _GeneratedDeck(**cached)
            quota = await self.quota_service.get_status(db, user_key)
            was_cached = True
        else:
            quota = await self.quota_service.consume_ai_quota(
                db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
            )
            try:
                prompt = build_flashcards_prompt(title=source.title, content=source.raw_text[:20000], count=count)
                deck = await self.gemini.generate_json(
                    prompt,
                    _GeneratedDeck,
                    system_instruction=FLASHCARDS_SYSTEM_INSTRUCTION,
                )
            except Exception:
                await self.quota_service.refund_ai_quota(db, user_key=user_key)
                raise
            await self.cache.set_json(cache_key, deck.model_dump())
            was_cached = False

        rows = [
            Flashcard(
                source_id=source_id,
                user_key=user_key,
                question=item.question,
                answer=item.answer,
                citation_label=item.citation_label or None,
            )
            for item in deck.cards
        ]
        db.add_all(rows)
        await db.commit()
        for row in rows:
            await db.refresh(row)
        await self.cache.delete(CacheService.key("user", user_key))
        return [self._to_response(r) for r in rows], quota, was_cached

    async def list_due(self, db: AsyncSession, *, user_key: str, source_id: str | None = None) -> list[FlashcardResponse]:
        rows = await self.study_repo.list_due_flashcards(db, user_key=user_key, source_id=source_id)
        return [self._to_response(r) for r in rows]

    async def list_by_source(self, db: AsyncSession, *, user_key: str, source_id: str) -> list[FlashcardResponse]:
        rows = await self.study_repo.list_flashcards(db, source_id=source_id, user_key=user_key)
        return [self._to_response(r) for r in rows]

    async def review_card(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        card_id: str,
        rating: ReviewRating,
    ) -> FlashcardResponse:
        card = await self.study_repo.get_flashcard(db, card_id=card_id, user_key=user_key)
        if card is None:
            raise NotFoundError("Flashcard not found.")

        updated = calculate_sm2(
            rating=rating,
            easiness_factor=card.easiness_factor,
            interval_days=card.interval_days,
            repetitions=card.repetitions,
        )
        card.easiness_factor = updated.easiness_factor
        card.interval_days = updated.interval_days
        card.repetitions = updated.repetitions
        card.next_review_at = updated.next_review_at
        await db.commit()
        await db.refresh(card)
        await self.cache.delete(CacheService.key("user", user_key))
        return self._to_response(card)

    @staticmethod
    def _to_response(row: Flashcard) -> FlashcardResponse:
        return FlashcardResponse(
            id=row.id,
            source_id=row.source_id,
            question=row.question,
            answer=row.answer,
            citation_label=row.citation_label,
            easiness_factor=row.easiness_factor,
            interval_days=row.interval_days,
            repetitions=row.repetitions,
            next_review_at=row.next_review_at,
        )
