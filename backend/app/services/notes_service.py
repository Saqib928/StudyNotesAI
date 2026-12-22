"""Structured handwritten study notes generation, caching, windowing, and Markdown export."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.prompts import NOTES_SYSTEM_INSTRUCTION, build_notes_prompt
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.models.study import StudyNote, StudySource
from app.repositories.study_repo import StudyRepository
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
        study_repo: StudyRepository | None = None,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.quota_service = quota_service
        self.gemini = gemini
        self.study_repo = study_repo or StudyRepository()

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
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")

        existing = await self.study_repo.get_note(db, source_id=source_id, user_key=user_key, exam_mode=exam_mode)
        if existing is not None:
            quota = await self.quota_service.get_status(db, user_key)
            return self._to_response(existing), quota, True

        cache_key = CacheService.key("notes", source.content_hash, exam_mode)
        cached_payload = await self.cache.get_json(cache_key)
        if cached_payload is not None:
            note_row = await self._save_note(
                db, source=source, user_key=user_key, exam_mode=exam_mode, payload_json=cached_payload
            )
            quota = await self.quota_service.get_status(db, user_key)
            return self._to_response(note_row), quota, True

        lock_key = CacheService.key("lock", "notes", f"{source.content_hash}:{exam_mode}")
        if not await self.cache.acquire_lock(lock_key):
            raise ConflictError("Notes generation for this lecture is already in progress. Please wait a few seconds.")

        quota_charged = False
        try:
            quota = await self.quota_service.consume_ai_quota(
                db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
            )
            quota_charged = True

            payload = await self._generate_windowed_notes(source, exam_mode)
            payload_dict = payload.model_dump()
            await self.cache.set_json(cache_key, payload_dict)

            note_row = await self._save_note(
                db, source=source, user_key=user_key, exam_mode=exam_mode, payload_json=payload_dict
            )
            return self._to_response(note_row), quota, False
        except Exception:
            await db.rollback()
            if quota_charged:
                await self.quota_service.refund_ai_quota(db, user_key=user_key)
            raise
        finally:
            await self.cache.release_lock(lock_key)

    async def get_notes(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        source_id: str,
        exam_mode: str | None = None,
    ) -> StudyNoteResponse:
        note = await self.study_repo.get_note(db, source_id=source_id, user_key=user_key, exam_mode=exam_mode)
        if note is None:
            raise NotFoundError("No generated notes found for this lecture mode yet.")
        return self._to_response(note)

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
            part = await self.gemini.generate_json(
                prompt,
                StudyNotesPayload,
                system_instruction=NOTES_SYSTEM_INSTRUCTION,
            )
            merged_sections.extend(part.sections)

        return StudyNotesPayload(
            subject=source.subject,
            lecture_title=source.title,
            exam_mode="quick_revision" if exam_mode == "quick_revision" else "exam_detailed",
            sections=merged_sections[:30],
        )

    @staticmethod
    async def _save_note(
        db: AsyncSession,
        *,
        source: StudySource,
        user_key: str,
        exam_mode: str,
        payload_json: dict,
    ) -> StudyNote:
        note_row = StudyNote(
            source_id=source.id,
            user_key=user_key,
            exam_mode=exam_mode,
            content_hash=source.content_hash,
            payload_json=payload_json,
        )
        db.add(note_row)
        await db.commit()
        await db.refresh(note_row)
        return note_row

    @staticmethod
    def _to_response(row: StudyNote) -> StudyNoteResponse:
        return StudyNoteResponse(
            id=row.id,
            source_id=row.source_id,
            exam_mode="quick_revision" if row.exam_mode == "quick_revision" else "exam_detailed",
            notes=StudyNotesPayload(**row.payload_json),
            created_at=row.created_at,
        )
