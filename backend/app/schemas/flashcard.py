"""Pydantic schemas for flashcard generation and SM-2 spaced repetition reviews."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.ai.sm2 import ReviewRating


class GenerateFlashcardsRequest(BaseModel):
    source_id: str = Field(min_length=8, max_length=64)
    count: int = Field(default=8, ge=3, le=20)


class ReviewFlashcardRequest(BaseModel):
    rating: ReviewRating


class FlashcardResponse(BaseModel):
    id: str
    source_id: str
    question: str
    answer: str
    citation_label: str | None = None
    easiness_factor: float
    interval_days: int
    repetitions: int
    next_review_at: datetime
