"""Human-style Cornell/topper study notes generation, caching, windowing, and Markdown export."""

import asyncio
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.note_style import humanize_notes_payload
from app.ai.prompts import NOTES_SYSTEM_INSTRUCTION, build_notes_prompt
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.models.study import StudyNote, StudySource
from app.repositories.study_repo import StudyRepository
from app.schemas.common import QuotaInfo
from app.schemas.note import NoteSection, StudyNoteResponse, StudyNotesPayload
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService

_NOTES_CACHE_VERSION = "v2"
_NOTES_TEMPERATURE = 0.45


def _merge_unique(existing: list[str], additions: list[str], *, limit: int) -> list[str]:
    seen = {item.lower().strip() for item in existing if item.strip()}
    merged = list(existing)
    for item in additions:
        cleaned = item.strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            merged.append(cleaned)
            if len(merged) >= limit:
                break
    return merged


class NotesService:
    """Generates, humanizes, caches, regenerates, and exports structured study notes."""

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
        force_regenerate: bool = False,
    ) -> tuple[StudyNoteResponse, QuotaInfo, bool]:
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")

        existing = await self.study_repo.get_note(db, source_id=source_id, user_key=user_key, exam_mode=exam_mode)
        cache_key = CacheService.key("notes", _NOTES_CACHE_VERSION, source.content_hash, exam_mode)

        if not force_regenerate:
            if existing is not None:
                quota = await self.quota_service.get_status(db, user_key)
                return self._to_response(existing), quota, True

            cached_payload = await self.cache.get_json(cache_key)
            if cached_payload is not None:
                note_row = await self._upsert_note(
                    db,
                    existing=None,
                    source=source,
                    user_key=user_key,
                    exam_mode=exam_mode,
                    payload_json=cached_payload,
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

            payload = humanize_notes_payload(await self._generate_windowed_notes(source, exam_mode))
            payload_dict = payload.model_dump()
            await self.cache.set_json(cache_key, payload_dict)

            note_row = await self._upsert_note(
                db,
                existing=existing if force_regenerate else None,
                source=source,
                user_key=user_key,
                exam_mode=exam_mode,
                payload_json=payload_dict,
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
        """Render Cornell/topper study notes into clean portable Markdown."""
        mode_label = "Quick Revision" if notes.exam_mode == "quick_revision" else "Exam Detailed"
        lines = [f"# {notes.lecture_title}", f"**Subject:** {notes.subject} | **Mode:** {mode_label}", ""]

        if notes.big_picture:
            lines.extend([f"> **Big Picture:** {notes.big_picture}", ""])
        if notes.key_symbols:
            lines.extend([f"**Notation / Symbols:** {' · '.join(notes.key_symbols)}", ""])

        for idx, sec in enumerate(notes.sections, start=1):
            ref = f" `{sec.time_ref}`" if sec.time_ref else ""
            lines.append(f"## {idx}. {sec.topic_heading}{ref}")
            if sec.cue_question:
                lines.append(f"*Cue: {sec.cue_question}*")
            for pt in sec.key_points:
                lines.append(f"- {pt}")

            if sec.flow_steps:
                lines.extend(["", f"**Flow:** {' → '.join(sec.flow_steps)}"])

            if sec.comparison and sec.comparison.rows:
                comp = sec.comparison
                lines.extend(
                    [
                        "",
                        f"| Aspect | {comp.left_label} | {comp.right_label} |",
                        "| --- | --- | --- |",
                        *(f"| {r.aspect} | {r.left} | {r.right} |" for r in comp.rows),
                    ]
                )

            if sec.definition_or_formula:
                lines.extend(["", f"> **Definition / Formula:** {sec.definition_or_formula}"])
            if sec.worked_example:
                lines.extend(["", f"> **Example / Dry Run:** {sec.worked_example}"])
            if sec.memory_hook:
                lines.extend(["", f"> **Memory Hook:** {sec.memory_hook}"])
            if sec.common_mistake:
                lines.extend(["", f"> **Watch Out (Common Trap):** {sec.common_mistake}"])
            if sec.exam_tip:
                lines.extend(["", f"> **Exam Tip:** {sec.exam_tip}"])
            lines.append("")

        if notes.self_test_questions:
            lines.append("## Test Yourself (Closed Book)")
            for q in notes.self_test_questions:
                lines.append(f"- [ ] {q}")
            lines.append("")

        return "\n".join(lines)

    async def _generate_windowed_notes(self, source: StudySource, exam_mode: str) -> StudyNotesPayload:
        window_size = 18000
        text = source.raw_text
        windows = [text[i : i + window_size] for i in range(0, len(text), window_size)] or [text]
        merged_sections: list[NoteSection] = []
        big_picture = ""
        key_symbols: list[str] = []
        self_test_questions: list[str] = []

        for idx, win in enumerate(windows[:6]):
            if idx > 0:
                await asyncio.sleep(0.5)
            prompt = build_notes_prompt(
                title=source.title,
                subject=source.subject,
                exam_mode=exam_mode,
                transcript_window=win,
                is_first_window=(idx == 0),
            )
            part = await self.gemini.generate_json(
                prompt,
                StudyNotesPayload,
                system_instruction=NOTES_SYSTEM_INSTRUCTION,
                temperature=_NOTES_TEMPERATURE,
            )
            if not big_picture and part.big_picture.strip():
                big_picture = part.big_picture.strip()
            key_symbols = _merge_unique(key_symbols, part.key_symbols, limit=10)
            self_test_questions = _merge_unique(self_test_questions, part.self_test_questions, limit=6)
            merged_sections.extend(part.sections)

        resolved_mode: Literal["quick_revision", "exam_detailed"] = (
            "quick_revision" if exam_mode == "quick_revision" else "exam_detailed"
        )
        return StudyNotesPayload(
            subject=source.subject,
            lecture_title=source.title,
            exam_mode=resolved_mode,
            big_picture=big_picture,
            key_symbols=key_symbols,
            sections=merged_sections[:30],
            self_test_questions=self_test_questions,
        )

    @staticmethod
    async def _upsert_note(
        db: AsyncSession,
        *,
        existing: StudyNote | None,
        source: StudySource,
        user_key: str,
        exam_mode: str,
        payload_json: dict,
    ) -> StudyNote:
        if existing is not None:
            existing.content_hash = source.content_hash
            existing.payload_json = payload_json
            note_row = existing
        else:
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
