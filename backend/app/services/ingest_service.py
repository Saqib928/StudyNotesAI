"""Lecture ingestion service: YouTube (CrewAI), PDF (pypdf), Raw Text, SHA-256 dedupe, and ChromaDB."""

import hashlib
import re
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStorePort
from app.ai.youtube_crew import TranscriptSegment, YouTubeTranscriptCrew, format_timestamp
from app.core.config import Settings
from app.core.errors import ErrorCode, NotFoundError, PayloadTooLargeError, SourceExtractionError
from app.models.study import SourceChunk, StudySource
from app.repositories.study_repo import StudyRepository
from app.schemas.common import QuotaInfo
from app.schemas.source import SourceDetail, SourceSummary
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService


def compute_content_hash(text: str) -> str:
    """Normalize whitespace/casing and compute deterministic SHA-256 content_hash."""
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(normalized.encode()).hexdigest()


def extract_pdf_pages(file_bytes: bytes) -> tuple[str, list[tuple[int, str]], int]:
    """Validate %PDF- magic header and extract text per page; reject scanned PDFs (<50 chars)."""
    if not file_bytes.lstrip().startswith(b"%PDF-"):
        raise SourceExtractionError(
            ErrorCode.PDF_NO_EXTRACTABLE_TEXT,
            "Invalid file format. Please upload a valid PDF file.",
        )

    try:
        reader = PdfReader(BytesIO(file_bytes))
    except Exception as exc:
        raise SourceExtractionError(
            ErrorCode.PDF_NO_EXTRACTABLE_TEXT,
            "Could not read PDF file. Ensure it is a valid, uncorrupted PDF.",
        ) from exc

    pages: list[tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append((idx, text))

    combined = "\n\n".join(text for _, text in pages)
    if len(combined.strip()) < 50:
        raise SourceExtractionError(
            ErrorCode.PDF_NO_EXTRACTABLE_TEXT,
            "This PDF appears scanned or image-only. Please upload a text-based PDF or paste the transcript.",
            details={"fallback_action": "paste_transcript"},
        )
    return combined, pages, len(reader.pages)


def build_chunks_from_segments(
    segments: list[TranscriptSegment],
    *,
    max_chars_per_chunk: int = 1200,
) -> list[dict]:
    """Group timestamped segments into ~1200-char RAG chunks preserving start timestamp."""
    chunks: list[dict] = []
    buf: list[str] = []
    buf_len = 0
    start_sec = segments[0].start_seconds if segments else 0

    for seg in segments:
        if buf and buf_len + len(seg.text) > max_chars_per_chunk:
            chunks.append(
                {
                    "text": " ".join(buf),
                    "timestamp_start": start_sec,
                    "page_num": None,
                    "citation_label": format_timestamp(start_sec),
                }
            )
            buf = []
            buf_len = 0
            start_sec = seg.start_seconds
        buf.append(seg.text)
        buf_len += len(seg.text) + 1

    if buf:
        chunks.append(
            {
                "text": " ".join(buf),
                "timestamp_start": start_sec,
                "page_num": None,
                "citation_label": format_timestamp(start_sec),
            }
        )
    return chunks


def build_chunks_from_pages(
    pages: list[tuple[int, str]],
    *,
    max_chars_per_chunk: int = 1200,
    overlap_chars: int = 180,
) -> list[dict]:
    """Split PDF/text pages on sentence boundaries with sliding overlap tagged with [Page N]."""
    chunks: list[dict] = []
    step_overlap = max(0, min(overlap_chars, max_chars_per_chunk // 3))

    for page_num, text in pages:
        cleaned = text.strip()
        if not cleaned:
            continue
        start = 0
        n = len(cleaned)
        while start < n:
            end = min(start + max_chars_per_chunk, n)
            if end < n:
                # Prefer breaking at a sentence or whitespace boundary to preserve formulas/terms.
                boundary = max(
                    cleaned.rfind(". ", start + max_chars_per_chunk // 2, end),
                    cleaned.rfind("\n", start + max_chars_per_chunk // 2, end),
                    cleaned.rfind(" ", start + max_chars_per_chunk // 2, end),
                )
                if boundary > start:
                    end = boundary + 1
            part = cleaned[start:end].strip()
            if part:
                chunks.append(
                    {
                        "text": part,
                        "timestamp_start": None,
                        "page_num": page_num,
                        "citation_label": f"[Page {page_num}]",
                    }
                )
            if end >= n:
                break
            next_start = max(end - step_overlap, start + 1)
            start = next_start
    return chunks


class IngestService:
    """Orchestrates extraction, SHA-256 deduplication, chunking, embedding, and indexing."""

    def __init__(
        self,
        settings: Settings,
        cache: CacheService,
        quota_service: QuotaService,
        gemini: GeminiClient,
        vector_store: VectorStorePort,
        study_repo: StudyRepository | None = None,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.quota_service = quota_service
        self.gemini = gemini
        self.vector_store = vector_store
        self.study_repo = study_repo or StudyRepository()
        self.youtube_crew = YouTubeTranscriptCrew(settings)

    async def ingest_youtube_or_text(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        source_type: str,
        youtube_url: str | None,
        raw_text: str | None,
        title: str | None,
        subject: str,
    ) -> tuple[SourceDetail, QuotaInfo, bool]:
        if source_type == "youtube":
            assert youtube_url is not None
            video_id, segments, duration = await self.youtube_crew.run(youtube_url)
            full_text = "\n".join(f"{format_timestamp(s.start_seconds)} {s.text}" for s in segments)
            chunks = build_chunks_from_segments(segments)
            resolved_title = title or f"YouTube Lecture ({video_id})"
            return await self._persist_source(
                db,
                user_key=user_key,
                is_guest=is_guest,
                client_ip=client_ip,
                source_type="youtube",
                title=resolved_title,
                subject=subject,
                source_ref=video_id,
                raw_text=full_text,
                duration_or_pages=duration,
                chunks=chunks,
            )

        assert raw_text is not None
        cleaned = raw_text.strip()
        chunks = build_chunks_from_pages([(1, cleaned)])
        resolved_title = title or "Pasted Lecture Notes"
        return await self._persist_source(
            db,
            user_key=user_key,
            is_guest=is_guest,
            client_ip=client_ip,
            source_type="text",
            title=resolved_title,
            subject=subject,
            source_ref="pasted-text",
            raw_text=cleaned,
            duration_or_pages=f"{len(cleaned)} chars",
            chunks=chunks,
        )

    async def ingest_pdf(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        filename: str,
        file_bytes: bytes,
        title: str | None,
        subject: str,
    ) -> tuple[SourceDetail, QuotaInfo, bool]:
        if len(file_bytes) > self.settings.max_pdf_bytes:
            raise PayloadTooLargeError(
                ErrorCode.PDF_TOO_LARGE,
                f"PDF exceeds maximum allowed size of {self.settings.max_pdf_size_mb} MB.",
            )
        combined_text, pages, page_count = extract_pdf_pages(file_bytes)
        chunks = build_chunks_from_pages(pages)
        return await self._persist_source(
            db,
            user_key=user_key,
            is_guest=is_guest,
            client_ip=client_ip,
            source_type="pdf",
            title=title or filename,
            subject=subject,
            source_ref=filename,
            raw_text=combined_text,
            duration_or_pages=f"{page_count} pages",
            chunks=chunks,
        )

    async def list_sources(self, db: AsyncSession, user_key: str) -> list[SourceSummary]:
        rows_with_counts = await self.study_repo.list_sources_with_counts(db, user_key)
        return [
            SourceSummary(
                id=row.id,
                source_type=row.source_type,
                title=row.title,
                subject=row.subject,
                source_ref=row.source_ref,
                duration_or_pages=row.duration_or_pages,
                was_truncated=row.was_truncated,
                chunk_count=cnt,
                created_at=row.created_at,
            )
            for row, cnt in rows_with_counts
        ]

    async def delete_source(self, db: AsyncSession, *, user_key: str, source_id: str) -> None:
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")
        await self.vector_store.delete_source(source_id, user_key=user_key)
        await db.delete(source)
        await db.commit()
        await self.cache.delete(CacheService.key("user", user_key))

    async def _persist_source(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        source_type: str,
        title: str,
        subject: str,
        source_ref: str,
        raw_text: str,
        duration_or_pages: str,
        chunks: list[dict],
    ) -> tuple[SourceDetail, QuotaInfo, bool]:
        was_truncated = len(raw_text) > self.settings.max_transcript_chars
        bounded_text = raw_text[: self.settings.max_transcript_chars]
        content_hash = compute_content_hash(bounded_text)

        existing = await self.study_repo.find_source_by_hash(db, user_key=user_key, content_hash=content_hash)
        if existing is not None:
            cnt = await self.study_repo.count_source_chunks(db, existing.id)
            quota = await self.quota_service.get_status(db, user_key)
            return (
                SourceDetail(
                    id=existing.id,
                    source_type=existing.source_type,
                    title=existing.title,
                    subject=existing.subject,
                    source_ref=existing.source_ref,
                    duration_or_pages=existing.duration_or_pages,
                    was_truncated=existing.was_truncated,
                    chunk_count=cnt,
                    created_at=existing.created_at,
                    content_hash=existing.content_hash,
                    deduplicated=True,
                ),
                quota,
                True,
            )

        quota = await self.quota_service.consume_ai_quota(
            db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
        )

        try:
            source = StudySource(
                user_key=user_key,
                source_type=source_type,
                title=title,
                subject=subject,
                source_ref=source_ref,
                content_hash=content_hash,
                raw_text=bounded_text,
                duration_or_pages=duration_or_pages,
                was_truncated=was_truncated,
            )
            db.add(source)
            await db.flush()

            chunk_rows = [
                SourceChunk(
                    source_id=source.id,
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

            embeddings = await self.gemini.embed_texts([c.text for c in chunk_rows])
            await self.vector_store.upsert_chunks(
                source_id=source.id,
                user_key=user_key,
                chunk_ids=[c.id for c in chunk_rows],
                texts=[c.text for c in chunk_rows],
                embeddings=embeddings,
                citations=[c.citation_label for c in chunk_rows],
            )
            await db.commit()
            await db.refresh(source)
        except Exception:
            await db.rollback()
            await self.quota_service.refund_ai_quota(db, user_key=user_key)
            raise

        await self.cache.delete(CacheService.key("user", user_key))

        return (
            SourceDetail(
                id=source.id,
                source_type=source.source_type,
                title=source.title,
                subject=source.subject,
                source_ref=source.source_ref,
                duration_or_pages=source.duration_or_pages,
                was_truncated=source.was_truncated,
                chunk_count=len(chunk_rows),
                created_at=source.created_at,
                content_hash=source.content_hash,
                deduplicated=False,
            ),
            quota,
            False,
        )
