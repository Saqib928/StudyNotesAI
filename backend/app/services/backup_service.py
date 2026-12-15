"""1-click portable JSON workspace export/import for ephemeral free-tier hosting."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study import Flashcard, StudyNote, StudySource
from app.schemas.backup import WorkspaceBackupBundle


class BackupService:
    """Exports and restores user study sources, notes, and SM-2 flashcard progress."""

    async def export_workspace(self, db: AsyncSession, user_key: str) -> WorkspaceBackupBundle:
        sources = (await db.execute(select(StudySource).where(StudySource.user_key == user_key))).scalars().all()
        notes = (await db.execute(select(StudyNote).where(StudyNote.user_key == user_key))).scalars().all()
        cards = (await db.execute(select(Flashcard).where(Flashcard.user_key == user_key))).scalars().all()

        return WorkspaceBackupBundle(
            exported_at_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            sources=[
                {
                    "id": s.id,
                    "source_type": s.source_type,
                    "title": s.title,
                    "subject": s.subject,
                    "source_ref": s.source_ref,
                    "content_hash": s.content_hash,
                    "raw_text": s.raw_text,
                    "duration_or_pages": s.duration_or_pages,
                }
                for s in sources
            ],
            notes=[
                {
                    "source_id": n.source_id,
                    "exam_mode": n.exam_mode,
                    "content_hash": n.content_hash,
                    "payload_json": n.payload_json,
                }
                for n in notes
            ],
            flashcards=[
                {
                    "source_id": c.source_id,
                    "question": c.question,
                    "answer": c.answer,
                    "citation_label": c.citation_label,
                    "easiness_factor": c.easiness_factor,
                    "interval_days": c.interval_days,
                    "repetitions": c.repetitions,
                }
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
            old_id = str(src["id"])
            new_row = StudySource(
                user_key=user_key,
                source_type=src["source_type"],
                title=src["title"],
                subject=src.get("subject", "General Study"),
                source_ref=src.get("source_ref"),
                content_hash=src["content_hash"],
                raw_text=src["raw_text"],
                duration_or_pages=src.get("duration_or_pages"),
            )
            db.add(new_row)
            await db.flush()
            id_map[old_id] = new_row.id
            imported_sources += 1

        for note in bundle.notes:
            mapped_source = id_map.get(str(note["source_id"]))
            if mapped_source:
                db.add(
                    StudyNote(
                        source_id=mapped_source,
                        user_key=user_key,
                        exam_mode=note["exam_mode"],
                        content_hash=note["content_hash"],
                        payload_json=note["payload_json"],
                    )
                )

        for card in bundle.flashcards:
            mapped_source = id_map.get(str(card["source_id"]))
            if mapped_source:
                db.add(
                    Flashcard(
                        source_id=mapped_source,
                        user_key=user_key,
                        question=card["question"],
                        answer=card["answer"],
                        citation_label=card.get("citation_label"),
                        easiness_factor=float(card.get("easiness_factor", 2.5)),
                        interval_days=int(card.get("interval_days", 0)),
                        repetitions=int(card.get("repetitions", 0)),
                    )
                )

        await db.commit()
        return {"imported_sources": imported_sources}
