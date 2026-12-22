"""1-click portable JSON workspace export/import with chunk and vector reconstruction."""

import logging
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStorePort
from app.models.study import Flashcard, SourceChunk, StudyNote, StudySource
from app.schemas.backup import (
    BackupFlashcardItem,
    BackupNoteItem,
    BackupSourceItem,
    WorkspaceBackupBundle,
)
from app.schemas.note import StudyNotesPayload
from app.services.ingest_service import build_chunks_from_pages

logger = logging.getLogger("studynote.backup")


def _normalize_source_type(value: str) -> Literal["youtube", "pdf", "text"]:
    if value == "youtube":
        return "youtube"
    if value == "pdf":
        return "pdf"
    return "text"


def _normalize_exam_mode(value: str) -> Literal["quick_revision", "exam_detailed"]:
    return "quick_revision" if value == "quick_revision" else "exam_detailed"


class BackupService:
    """Exports and restores user sources, notes, SM-2 flashcards, and search chunks."""

    def __init__(
        self,
        gemini: GeminiClient | None = None,
        vector_store: VectorStorePort | None = None,
    ) -> None:
        self.gemini = gemini
        self.vector_store = vector_store

    async def export_workspace(self, db: AsyncSession, user_key: str) -> WorkspaceBackupBundle:
        sources = (await db.execute(select(StudySource).where(StudySource.user_key == user_key))).scalars().all()
        notes = (await db.execute(select(StudyNote).where(StudyNote.user_key == user_key))).scalars().all()
        cards = (await db.execute(select(Flashcard).where(Flashcard.user_key == user_key))).scalars().all()

        return WorkspaceBackupBundle(
            exported_at_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            sources=[
                BackupSourceItem(
                    id=s.id,
                    source_type=_normalize_source_type(s.source_type),
                    title=s.title,
                    subject=s.subject,
                    source_ref=s.source_ref,
                    content_hash=s.content_hash,
                    raw_text=s.raw_text,
                    duration_or_pages=s.duration_or_pages,
                )
                for s in sources
            ],
            notes=[
                BackupNoteItem(
                    source_id=n.source_id,
                    exam_mode=_normalize_exam_mode(n.exam_mode),
                    content_hash=n.content_hash,
                    payload_json=StudyNotesPayload(**n.payload_json),
                )
                for n in notes
            ],
            flashcards=[
                BackupFlashcardItem(
                    source_id=c.source_id,
                    question=c.question,
                    answer=c.answer,
                    citation_label=c.citation_label,
                    easiness_factor=c.easiness_factor,
                    interval_days=c.interval_days,
                    repetitions=c.repetitions,
                )
                for c in cards
            ],
        )

    async def import_workspace(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        bundle: WorkspaceBackupBundle,
    ) -> dict[str, int]:
        id_map: dict[str, str] = {}
        imported_sources = 0

        for src in bundle.sources:
            new_row = StudySource(
                user_key=user_key,
                source_type=src.source_type,
                title=src.title,
                subject=src.subject,
                source_ref=src.source_ref,
                content_hash=src.content_hash,
                raw_text=src.raw_text,
                duration_or_pages=src.duration_or_pages,
            )
            db.add(new_row)
            await db.flush()
            id_map[src.id] = new_row.id
            imported_sources += 1

            # Rebuild searchable chunks so BM25 & vector search work immediately after restore.
            chunks = build_chunks_from_pages([(1, src.raw_text)])
            chunk_rows = [
                SourceChunk(
                    source_id=new_row.id,
                    chunk_index=idx,
                    text=ch["text"],
                    timestamp_start=ch["timestamp_start"],
                    page_num=ch["page_num"],
                    citation_label=ch["citation_label"],
                )
                for idx, ch in enumerate(chunks)
            ]
            db.add_all(chunk_rows)
            await db.flush()

            if self.gemini and self.vector_store and self.gemini.is_configured():
                try:
                    embeddings = await self.gemini.embed_texts([c.text for c in chunk_rows])
                    await self.vector_store.upsert_chunks(
                        source_id=new_row.id,
                        user_key=user_key,
                        chunk_ids=[c.id for c in chunk_rows],
                        texts=[c.text for c in chunk_rows],
                        embeddings=embeddings,
                        citations=[c.citation_label for c in chunk_rows],
                    )
                except Exception as exc:
                    logger.warning("backup_vector_reindex_failed source_id=%s error=%s", new_row.id, exc)

        for note in bundle.notes:
            mapped_source = id_map.get(note.source_id)
            if mapped_source:
                db.add(
                    StudyNote(
                        source_id=mapped_source,
                        user_key=user_key,
                        exam_mode=note.exam_mode,
                        content_hash=note.content_hash,
                        payload_json=note.payload_json.model_dump(),
                    )
                )

        for card in bundle.flashcards:
            mapped_source = id_map.get(card.source_id)
            if mapped_source:
                db.add(
                    Flashcard(
                        source_id=mapped_source,
                        user_key=user_key,
                        question=card.question,
                        answer=card.answer,
                        citation_label=card.citation_label,
                        easiness_factor=card.easiness_factor,
                        interval_days=card.interval_days,
                        repetitions=card.repetitions,
                    )
                )

        await db.commit()
        return {"imported_sources": imported_sources}
