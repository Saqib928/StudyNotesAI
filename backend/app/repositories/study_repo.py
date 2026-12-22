"""Unified SQLAlchemy repository for study sources, chunks, notes, chats, and flashcards."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.hybrid_search import HybridCandidate, score_bm25, tokenize
from app.models.study import ChatMessage, Flashcard, SourceChunk, StudyNote, StudySource


@dataclass(frozen=True)
class LexicalSearchHit:
    """Bounded top-K lexical match returned directly by Postgres tsvector or SQLite FTS5."""

    chunk_id: str
    source_id: str
    source_title: str
    source_type: str
    subject: str
    text: str
    citation_label: str
    bm25_score: float


_RawLexicalRow = tuple[str, str, str, str, str, str, str, float]


def _unpack_lexical_rows(raw_rows: list) -> list[_RawLexicalRow]:
    return [
        (str(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4]), str(r[5]), str(r[6]), float(r[7] or 0.0))
        for r in raw_rows
    ]


def _build_scope_filters(
    *,
    user_key: str,
    candidate_limit: int,
    source_id: str | None,
    exclude_source_id: str | None,
) -> tuple[str, dict[str, object]]:
    params: dict[str, object] = {"user_key": user_key, "limit": candidate_limit}
    clauses: list[str] = ["ss.user_key = :user_key"]
    if source_id is not None:
        clauses.append("ss.id = :source_id")
        params["source_id"] = source_id
    if exclude_source_id is not None:
        clauses.append("ss.id != :exclude_source_id")
        params["exclude_source_id"] = exclude_source_id
    return " AND ".join(clauses), params


def _rank_lexical_rows(query: str, rows: list[_RawLexicalRow], top_k: int) -> list[LexicalSearchHit]:
    """Calibrate DB lexical hits with local BM25 so single-row DBs & multi-term queries rank cleanly."""
    candidates = [
        HybridCandidate(chunk_id=r[0], source_id=r[1], text=r[5], citation_label=r[6])
        for r in rows
    ]
    local_scores = {c.chunk_id: c.bm25_score for c in score_bm25(query, candidates)}
    hits = [
        LexicalSearchHit(
            chunk_id=r[0],
            source_id=r[1],
            source_title=r[2],
            source_type=r[3],
            subject=r[4],
            text=r[5],
            citation_label=r[6],
            bm25_score=max(r[7], local_scores.get(r[0], 0.0)),
        )
        for r in rows
    ]
    hits.sort(key=lambda h: h.bm25_score, reverse=True)
    return hits[:top_k]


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

    async def list_sources_by_ids(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        source_ids: set[str],
    ) -> dict[str, StudySource]:
        """Fetch StudySource metadata by IDs scoped strictly to user_key."""
        if not source_ids:
            return {}
        rows = (
            await db.execute(
                select(StudySource).where(StudySource.user_key == user_key, StudySource.id.in_(source_ids))
            )
        ).scalars().all()
        return {row.id: row for row in rows}

    async def search_lexical_chunks(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        query: str,
        source_id: str | None = None,
        exclude_source_id: str | None = None,
        top_k: int = 5,
    ) -> list[LexicalSearchHit]:
        """Execute O(log N) DB-level lexical search (Postgres GIN tsvector or SQLite FTS5 BM25)."""
        tokens = tokenize(query)
        if not tokens:
            return []

        candidate_limit = max(top_k * 4, 20)
        bind = db.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"

        if dialect == "postgresql":
            rows = await self._search_postgres_fts(
                db, tokens, user_key=user_key, source_id=source_id, exclude_source_id=exclude_source_id, limit=candidate_limit
            )
        elif dialect == "sqlite":
            rows = await self._search_sqlite_fts(
                db, tokens, user_key=user_key, source_id=source_id, exclude_source_id=exclude_source_id, limit=candidate_limit
            )
        else:
            rows = await self._search_ilike_fallback(
                db, tokens[0], user_key=user_key, source_id=source_id, exclude_source_id=exclude_source_id, limit=candidate_limit
            )

        return _rank_lexical_rows(query, rows, top_k) if rows else []

    async def _search_postgres_fts(
        self,
        db: AsyncSession,
        tokens: list[str],
        *,
        user_key: str,
        source_id: str | None,
        exclude_source_id: str | None,
        limit: int,
    ) -> list[_RawLexicalRow]:
        scope_sql, params = _build_scope_filters(
            user_key=user_key, candidate_limit=limit, source_id=source_id, exclude_source_id=exclude_source_id
        )
        params["tsq"] = " | ".join(tokens)
        sql = text(
            f"""
            SELECT
                sc.id, sc.source_id, ss.title, ss.source_type, ss.subject, sc.text, sc.citation_label,
                ts_rank_cd(to_tsvector('english', sc.text), to_tsquery('english', :tsq)) AS rank_score
            FROM source_chunks sc
            JOIN study_sources ss ON sc.source_id = ss.id
            WHERE {scope_sql}
              AND to_tsvector('english', sc.text) @@ to_tsquery('english', :tsq)
            ORDER BY rank_score DESC
            LIMIT :limit
            """
        )
        result = await db.execute(sql, params)
        return _unpack_lexical_rows(list(result.all()))

    async def _search_sqlite_fts(
        self,
        db: AsyncSession,
        tokens: list[str],
        *,
        user_key: str,
        source_id: str | None,
        exclude_source_id: str | None,
        limit: int,
    ) -> list[_RawLexicalRow]:
        scope_sql, params = _build_scope_filters(
            user_key=user_key, candidate_limit=limit, source_id=source_id, exclude_source_id=exclude_source_id
        )
        params["fts_query"] = " OR ".join(f'"{tok}"' for tok in tokens)
        sql = text(
            f"""
            SELECT
                sc.id, sc.source_id, ss.title, ss.source_type, ss.subject, sc.text, sc.citation_label,
                (-bm25(source_chunks_fts)) AS rank_score
            FROM source_chunks_fts
            JOIN source_chunks sc ON source_chunks_fts.rowid = sc.rowid
            JOIN study_sources ss ON sc.source_id = ss.id
            WHERE source_chunks_fts MATCH :fts_query
              AND {scope_sql}
            ORDER BY bm25(source_chunks_fts) ASC
            LIMIT :limit
            """
        )
        result = await db.execute(sql, params)
        return _unpack_lexical_rows(list(result.all()))

    async def _search_ilike_fallback(
        self,
        db: AsyncSession,
        first_token: str,
        *,
        user_key: str,
        source_id: str | None,
        exclude_source_id: str | None,
        limit: int,
    ) -> list[_RawLexicalRow]:
        stmt = (
            select(SourceChunk, StudySource)
            .join(StudySource, SourceChunk.source_id == StudySource.id)
            .where(StudySource.user_key == user_key, SourceChunk.text.ilike(f"%{first_token}%"))
            .limit(limit)
        )
        if source_id:
            stmt = stmt.where(StudySource.id == source_id)
        if exclude_source_id:
            stmt = stmt.where(StudySource.id != exclude_source_id)
        pairs = (await db.execute(stmt)).all()
        return [
            (ch.id, ch.source_id, src.title, src.source_type, src.subject, ch.text, ch.citation_label, 0.0)
            for ch, src in pairs
        ]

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
