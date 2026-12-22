"""SQLAlchemy ORM models for study sources, chunks, notes, chats, and SM-2 flashcards."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DDL, JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, event
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class StudySource(Base):
    """Ingested YouTube lecture, PDF document, or pasted text owned by a user_key."""

    __tablename__ = "study_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    user_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)  # youtube | pdf | text
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(120), default="General Study", nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    duration_or_pages: Mapped[str | None] = mapped_column(String(64), nullable=True)
    was_truncated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SourceChunk(Base):
    """Timestamp- or page-tagged chunk stored alongside ChromaDB embeddings."""

    __tablename__ = "source_chunks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    source_id: Mapped[str] = mapped_column(String(64), ForeignKey("study_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_num: Mapped[int | None] = mapped_column(Integer, nullable=True)
    citation_label: Mapped[str] = mapped_column(String(32), nullable=False)


# Layer 03 Scalability: Postgres GIN tsvector index & SQLite FTS5 BM25 virtual table + sync triggers.
PG_TSV_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS ix_source_chunks_tsv "
    "ON source_chunks USING GIN (to_tsvector('english', text))"
)

SQLITE_FTS_STATEMENTS: tuple[str, ...] = (
    (
        "CREATE VIRTUAL TABLE IF NOT EXISTS source_chunks_fts USING fts5("
        "text, content='source_chunks', content_rowid='rowid', tokenize='porter unicode61')"
    ),
    (
        "CREATE TRIGGER IF NOT EXISTS source_chunks_ai AFTER INSERT ON source_chunks BEGIN "
        "INSERT INTO source_chunks_fts(rowid, text) VALUES (new.rowid, new.text); END"
    ),
    (
        "CREATE TRIGGER IF NOT EXISTS source_chunks_ad AFTER DELETE ON source_chunks BEGIN "
        "INSERT INTO source_chunks_fts(source_chunks_fts, rowid, text) "
        "VALUES ('delete', old.rowid, old.text); END"
    ),
    (
        "CREATE TRIGGER IF NOT EXISTS source_chunks_au AFTER UPDATE ON source_chunks BEGIN "
        "INSERT INTO source_chunks_fts(source_chunks_fts, rowid, text) "
        "VALUES ('delete', old.rowid, old.text); "
        "INSERT INTO source_chunks_fts(rowid, text) VALUES (new.rowid, new.text); END"
    ),
)

event.listen(SourceChunk.__table__, "after_create", DDL(PG_TSV_INDEX_SQL).execute_if(dialect="postgresql"))
for _stmt in SQLITE_FTS_STATEMENTS:
    event.listen(SourceChunk.__table__, "after_create", DDL(_stmt).execute_if(dialect="sqlite"))


class StudyNote(Base):
    """Structured handwritten notes generated for a StudySource."""

    __tablename__ = "study_notes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    source_id: Mapped[str] = mapped_column(String(64), ForeignKey("study_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    user_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    exam_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ChatMessage(Base):
    """Grounded Q&A chat message with inline citation metadata."""

    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    source_id: Mapped[str] = mapped_column(String(64), ForeignKey("study_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    user_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_grounded: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    guardrail_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    general_ai_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Flashcard(Base):
    """Lecture flashcard scheduled by deterministic SM-2 spaced repetition."""

    __tablename__ = "flashcards"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid.uuid4().hex)
    source_id: Mapped[str] = mapped_column(String(64), ForeignKey("study_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    user_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    citation_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    easiness_factor: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    interval_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

