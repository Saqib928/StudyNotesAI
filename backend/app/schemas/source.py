"""Pydantic DTOs for multi-source ingestion and cross-lecture semantic search."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class IngestTextOrYouTubeRequest(BaseModel):
    """Ingest either a YouTube lecture URL or pasted transcript/notes text."""

    source_type: Literal["youtube", "text"]
    youtube_url: str | None = Field(default=None, max_length=512)
    raw_text: str | None = Field(default=None, min_length=20, max_length=200000)
    title: str | None = Field(default=None, max_length=255)
    subject: str = Field(default="General Study", max_length=120)

    @model_validator(mode="after")
    def validate_source_fields(self) -> "IngestTextOrYouTubeRequest":
        if self.source_type == "youtube" and not (self.youtube_url and self.youtube_url.strip()):
            raise ValueError("youtube_url is required when source_type is 'youtube'.")
        if self.source_type == "text" and not (self.raw_text and self.raw_text.strip()):
            raise ValueError("raw_text is required when source_type is 'text'.")
        return self


class SourceSummary(BaseModel):
    """Compact lecture card returned in library and sidebar lists."""

    id: str
    source_type: str
    title: str
    subject: str
    source_ref: str | None = None
    duration_or_pages: str | None = None
    was_truncated: bool = False
    chunk_count: int = 0
    created_at: datetime


class SourceDetail(SourceSummary):
    """Full lecture metadata returned after ingestion or detail fetch."""

    content_hash: str
    deduplicated: bool = False


class SemanticSearchHit(BaseModel):
    """Ranked semantic search match across the user's ingested lectures."""

    source_id: str
    source_title: str
    source_type: str
    subject: str
    citation_label: str
    snippet: str
    score: float
    search_mode: Literal["hybrid", "lexical"]
