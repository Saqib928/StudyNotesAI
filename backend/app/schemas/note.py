"""Pydantic schemas for Gemini structured study notes and Markdown export."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SectionStyle = Literal["concept", "steps", "comparison", "formula", "recap"]


class ComparisonRow(BaseModel):
    """Single row inside an X vs Y comparison table."""

    aspect: str = Field(min_length=1, max_length=120)
    left: str = Field(min_length=1, max_length=280)
    right: str = Field(min_length=1, max_length=280)


class NoteComparison(BaseModel):
    """Compact two-column comparison table rendered instead of verbose prose bullets."""

    left_label: str = Field(min_length=1, max_length=80)
    right_label: str = Field(min_length=1, max_length=80)
    rows: list[ComparisonRow] = Field(default_factory=list, max_length=8)


class NoteSection(BaseModel):
    """Single variable-depth topic block modeled after real Cornell/topper student notes."""

    topic_heading: str = Field(min_length=1, max_length=255)
    section_style: SectionStyle = "concept"
    cue_question: str = Field(default="", max_length=180)
    time_ref: str = Field(default="", max_length=64)
    key_points: list[str] = Field(min_length=1, max_length=25)
    highlighted_phrases: list[str] = Field(default_factory=list, max_length=15)
    definition_or_formula: str | None = Field(default=None, max_length=1200)
    flow_steps: list[str] = Field(default_factory=list, max_length=8)
    comparison: NoteComparison | None = None
    worked_example: str | None = Field(default=None, max_length=1000)
    memory_hook: str | None = Field(default=None, max_length=400)
    common_mistake: str | None = Field(default=None, max_length=500)
    exam_tip: str = Field(default="", max_length=800)


class StudyNotesPayload(BaseModel):
    """Strict Gemini structured output schema for human-style handwritten study notes."""

    subject: str = Field(min_length=1, max_length=120)
    lecture_title: str = Field(min_length=1, max_length=255)
    exam_mode: Literal["quick_revision", "exam_detailed"]
    big_picture: str = Field(default="", max_length=600)
    key_symbols: list[str] = Field(default_factory=list, max_length=12)
    sections: list[NoteSection] = Field(min_length=1, max_length=30)
    self_test_questions: list[str] = Field(default_factory=list, max_length=8)


class GenerateNotesRequest(BaseModel):
    source_id: str = Field(min_length=8, max_length=64)
    exam_mode: Literal["quick_revision", "exam_detailed"] = "quick_revision"
    force_regenerate: bool = False


class StudyNoteResponse(BaseModel):
    id: str
    source_id: str
    exam_mode: str
    notes: StudyNotesPayload
    created_at: datetime
