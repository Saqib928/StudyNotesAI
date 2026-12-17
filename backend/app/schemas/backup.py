"""Strictly typed schemas for 1-click portable JSON workspace backup/restore."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.note import StudyNotesPayload


class BackupSourceItem(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    source_type: Literal["youtube", "pdf", "text"]
    title: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="General Study", max_length=120)
    source_ref: str | None = Field(default=None, max_length=512)
    content_hash: str = Field(min_length=16, max_length=64)
    raw_text: str = Field(min_length=1, max_length=250000)
    duration_or_pages: str | None = Field(default=None, max_length=64)


class BackupNoteItem(BaseModel):
    source_id: str = Field(min_length=1, max_length=64)
    exam_mode: Literal["quick_revision", "exam_detailed"]
    content_hash: str = Field(min_length=16, max_length=64)
    payload_json: StudyNotesPayload


class BackupFlashcardItem(BaseModel):
    source_id: str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=2000)
    citation_label: str | None = Field(default=None, max_length=32)
    easiness_factor: float = Field(default=2.5, ge=1.3, le=5.0)
    interval_days: int = Field(default=0, ge=0, le=36500)
    repetitions: int = Field(default=0, ge=0, le=10000)


class WorkspaceBackupBundle(BaseModel):
    """Portable JSON bundle mitigating ephemeral free-tier container resets."""

    version: str = Field(default="1.0", max_length=16)
    exported_at_utc: str = Field(max_length=64)
    sources: list[BackupSourceItem] = Field(default_factory=list, max_length=200)
    notes: list[BackupNoteItem] = Field(default_factory=list, max_length=400)
    flashcards: list[BackupFlashcardItem] = Field(default_factory=list, max_length=2000)
