"""Structured handwritten study notes generation, caching, windowing, and Markdown export."""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.prompts import build_notes_prompt
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models.study import StudyNote, StudySource
from app.schemas.common import QuotaInfo
from app.schemas.note import NoteSection, StudyNoteResponse, StudyNotesPayload
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService


class NotesService:
    """Generates, caches, and exports structured study notes."""

    def __init__(
        self,
        settings: Settings,
        cache: CacheService,
        quota_service: QuotaService,
        gemini: GeminiClient,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.quota_service = quota_service
        self.gemini = gemini

    async def generate_notes(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        source_id: str,
        exam_mode: str,
    ) -> tuple[StudyNoteResponse, QuotaInfo, bool]:
        source = (
            await db.execute(
                select(StudySource).where(StudySource.id == source_id, StudySource.user_key == user_key)
            )
        ).scalar_one_or_none()
        if source is None:
            raise NotFoundError("Study source not found.")

        existing = (
            await db.execute(
                select(StudyNote).where(
                    StudyNote.source_id == source_id,
                    StudyNote.user_key == user_key,
                    StudyNote.exam_mode == exam_mode,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            quota = await self.quota_service.get_status(db, user_key)
            return (
                StudyNoteResponse(
                    id=existing.id,
                    source_id=existing.source_id,
                    exam_mode=existing.exam_mode,
                    notes=StudyNotesPayload(**existing.payload_json),
                    created_at=existing.created_at,
                ),
                quota,
                True,
            )

        cache_key = CacheService.key("notes", source.content_hash, exam_mode)
        cached_payload = await self.cache.get_json(cache_key)
        if cached_payload is not None:
            note_row = StudyNote(
                source_id=source.id,
                user_key=user_key,
                exam_mode=exam_mode,
                content_hash=source.content_hash,
                payload_json=cached_payload,
            )
            db.add(note_row)
            await db.commit()
            await db.refresh(note_row)
            quota = await self.quota_service.get_status(db, user_key)
            return (
                StudyNoteResponse(
                    id=note_row.id,
                    source_id=note_row.source_id,
                    exam_mode=note_row.exam_mode,
                    notes=StudyNotesPayload(**cached_payload),
                    created_at=note_row.created_at,
                ),
                quota,
                True,
            )

        quota = await self.quota_service.consume_ai_quota(
            db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
        )

        lock_key = CacheService.key("lock", "notes", f"{source.content_hash}:{exam_mode}")
        await self.cache.acquire_lock(lock_key)
        try:
            payload = await self._generate_windowed_notes(source, exam_mode)
            payload_dict = payload.model_dump()
            await self.cache.set_json(cache_key, payload_dict)

            note_row = StudyNote(
                source_id=source.id,
                user_key=user_key,
                exam_mode=exam_mode,
                content_hash=source.content_hash,
                payload_json=payload_dict,
            )
            db.add(note_row)
            await db.commit()
            await db.refresh(note_row)

            return (
                StudyNoteResponse(
                    id=note_row.id,
                    source_id=note_row.source_id,
                    exam_mode=note_row.exam_mode,
                    notes=payload,
                    created_at=note_row.created_at,
                ),
                quota,
                False,
            )
        finally:
            await self.cache.release_lock(lock_key)

    async def get_notes(self, db: AsyncSession, *, user_key: str, source_id: str) -> StudyNoteResponse:
        note = (
            await db.execute(
                select(StudyNote)
                .where(StudyNote.source_id == source_id, StudyNote.user_key == user_key)
                .order_by(StudyNote.created_at.desc())
            )
        ).scalars().first()
        if note is None:
            raise NotFoundError("No generated notes found for this lecture yet.")
        return StudyNoteResponse(
            id=note.id,
            source_id=note.source_id,
            exam_mode=note.exam_mode,
            notes=StudyNotesPayload(**note.payload_json),
            created_at=note.created_at,
        )

    def to_markdown(self, notes: StudyNotesPayload) -> str:
        """Render structured notes into clean portable Markdown."""
        lines = [f"# {notes.lecture_title}", f"**Subject:** {notes.subject} | **Mode:** {notes.exam_mode}", ""]
        for idx, sec in enumerate(notes.sections, start=1):
            ref = f" `{sec.time_ref}`" if sec.time_ref else ""
            lines.append(f"## {idx}. {sec.topic_heading}{ref}")
            for pt in sec.key_points:
                lines.append(f"- {pt}")
            if sec.definition_or_formula:
                lines.append(f"\n> **Definition / Formula:** {sec.definition_or_formula}")
            if sec.exam_tip:
                lines.append(f"\n> **Exam Tip:** {sec.exam_tip}")
            lines.append("")
        return "\n".join(lines)

    async def _generate_windowed_notes(self, source: StudySource, exam_mode: str) -> StudyNotesPayload:
        window_size = 18000
        text = source.raw_text
        windows = [text[i : i + window_size] for i in range(0, len(text), window_size)] or [text]
        merged_sections: list[NoteSection] = []

        for idx, win in enumerate(windows[:6]):
            if idx > 0:
                await asyncio.sleep(0.5)
            prompt = build_notes_prompt(
                title=source.title,
                subject=source.subject,
                exam_mode=exam_mode,
                transcript_window=win,
            )
            part = await self.gemini.generate_json(prompt, StudyNotesPayload)
            merged_sections.extend(part.sections)

        return StudyNotesPayload(
            subject=source.subject,
            lecture_title=source.title,
            exam_mode="quick_revision" if exam_mode == "quick_revision" else "exam_detailed",
            sections=merged_sections[:30],
        )
