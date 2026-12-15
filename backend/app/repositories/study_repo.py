"""Unified SQLAlchemy repository for study sources, chunks, notes, chats, and flashcards."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study import ChatMessage, Flashcard, SourceChunk, StudyNote, StudySource


class StudyRepository:
    """Centralizes SQL queries for study domain entities, eliminating raw SQL from services."""

    async def get_source(self, db: AsyncSession, *, source_id: str, user_key: str) -> StudySource | None:
        return (
            await db.execute(
                select(StudySource).where(StudySource.id == source_id, StudySource.user_key == user_key)
            )
        ).scalar_one_or_none()

    async def find_source_by_hash(self, db: AsyncSession, *, user_key: str, content_hash: str) -> StudySource | None:
        return (
            await db.execute(
                select(StudySource).where(StudySource.user_key == user_key, StudySource.content_hash == content_hash)
            )
        ).scalar_one_or_none()

    async def list_sources_with_counts(self, db: AsyncSession, user_key: str) -> list[tuple[StudySource, int]]:
        """Fetch all user lectures and chunk counts in one single GROUP BY query (no N+1)."""
        stmt = (
            select(StudySource, func.count(SourceChunk.id))
            .outerjoin(SourceChunk, SourceChunk.source_id == StudySource.id)
            .where(StudySource.user_key == user_key)
            .group_by(StudySource.id)
            .order_by(StudySource.created_at.desc())
        )
        rows = (await db.execute(stmt)).all()
        return [(row[0], int(row[1])) for row in rows]

    async def count_source_chunks(self, db: AsyncSession, source_id: str) -> int:
        return (
            await db.execute(select(func.count(SourceChunk.id)).where(SourceChunk.source_id == source_id))
        ).scalar_one()

    async def list_chunks_for_user(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        source_id: str | None = None,
    ) -> list[tuple[SourceChunk, StudySource]]:
        stmt = (
            select(SourceChunk, StudySource)
            .join(StudySource, SourceChunk.source_id == StudySource.id)
            .where(StudySource.user_key == user_key)
        )
        if source_id:
            stmt = stmt.where(StudySource.id == source_id)
        rows = (await db.execute(stmt.order_by(SourceChunk.chunk_index.asc()))).all()
        return [(row[0], row[1]) for row in rows]

    async def get_note(
        self,
        db: AsyncSession,
        *,
        source_id: str,
        user_key: str,
        exam_mode: str | None = None,
    ) -> StudyNote | None:
        stmt = select(StudyNote).where(StudyNote.source_id == source_id, StudyNote.user_key == user_key)
        if exam_mode:
            stmt = stmt.where(StudyNote.exam_mode == exam_mode)
        return (await db.execute(stmt.order_by(StudyNote.created_at.desc()))).scalars().first()

    async def list_chat_history(self, db: AsyncSession, *, source_id: str, user_key: str) -> list[ChatMessage]:
        return list(
            (
                await db.execute(
                    select(ChatMessage)
                    .where(ChatMessage.source_id == source_id, ChatMessage.user_key == user_key)
                    .order_by(ChatMessage.created_at.asc())
                )
            ).scalars().all()
        )

    async def list_flashcards(self, db: AsyncSession, *, source_id: str, user_key: str) -> list[Flashcard]:
        return list(
            (
                await db.execute(
                    select(Flashcard)
                    .where(Flashcard.source_id == source_id, Flashcard.user_key == user_key)
                    .order_by(Flashcard.created_at.asc())
                )
            ).scalars().all()
        )

    async def list_due_flashcards(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        source_id: str | None = None,
    ) -> list[Flashcard]:
        now = datetime.now(UTC)
        stmt = select(Flashcard).where(Flashcard.user_key == user_key, Flashcard.next_review_at <= now)
        if source_id:
            stmt = stmt.where(Flashcard.source_id == source_id)
        return list((await db.execute(stmt.order_by(Flashcard.next_review_at.asc()))).scalars().all())

    async def get_flashcard(self, db: AsyncSession, *, card_id: str, user_key: str) -> Flashcard | None:
        return (
            await db.execute(select(Flashcard).where(Flashcard.id == card_id, Flashcard.user_key == user_key))
        ).scalar_one_or_none()
