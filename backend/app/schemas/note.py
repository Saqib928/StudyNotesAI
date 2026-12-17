"""Pydantic schemas for Gemini structured study notes and Markdown export."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class NoteSection(BaseModel):
    """Single topic block rendered on the handwritten notebook sheet."""

    topic_heading: str = Field(min_length=1, max_length=255)
    time_ref: str = Field(default="", max_length=64)
    key_points: list[str] = Field(min_length=1, max_length=25)
    highlighted_phrases: list[str] = Field(default_factory=list, max_length=15)
    definition_or_formula: str | None = Field(default=None, max_length=1200)
    exam_tip: str = Field(default="", max_length=800)


class StudyNotesPayload(BaseModel):
    """Strict Gemini structured output schema for handwritten study notes."""

    subject: str = Field(min_length=1, max_length=120)
    lecture_title: str = Field(min_length=1, max_length=255)
    exam_mode: Literal["quick_revision", "exam_detailed"]
    sections: list[NoteSection] = Field(min_length=1, max_length=30)


class GenerateNotesRequest(BaseModel):
    source_id: str = Field(min_length=8, max_length=64)
    exam_mode: Literal["quick_revision", "exam_detailed"] = "quick_revision"


class StudyNoteResponse(BaseModel):
    id: str
    source_id: str
    exam_mode: str
    notes: StudyNotesPayload
    created_at: datetime
