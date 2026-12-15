"""Hybrid RAG doubt-solver (Dense Vector + BM25 + RRF) and cross-lecture semantic search."""

import hashlib
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.hybrid_search import HybridCandidate, fuse_reciprocal_rank, score_bm25
from app.ai.prompts import (
    GENERAL_RAG_SYSTEM_INSTRUCTION,
    GROUNDED_RAG_SYSTEM_INSTRUCTION,
    build_grounded_rag_prompt,
)
from app.ai.vector_store import VectorStorePort
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models.study import ChatMessage
from app.repositories.study_repo import StudyRepository
from app.schemas.chat import ChatMessageResponse
from app.schemas.common import QuotaInfo
from app.schemas.source import SemanticSearchHit
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService

_CITATION_RE = re.compile(r"\[(?:\d{1,2}:\d{2}(?::\d{2})?|Page\s+\d+)\]")
_GUARDRAIL_TEXT = "This isn't covered in your uploaded lecture/notes."
_MAX_RELEVANT_DISTANCE = 0.72


class RagService:
    """Answers student doubts with Hybrid RAG and executes cross-lecture semantic search."""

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

    async def ask_doubt(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        is_guest: bool,
        client_ip: str | None,
        source_id: str,
        question: str,
        allow_general_ai: bool,
    ) -> tuple[ChatMessageResponse, QuotaInfo, bool]:
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")

        q_clean = question.strip()
        q_hash = hashlib.sha256(f"{source.content_hash}:{q_clean.lower()}:{allow_general_ai}".encode()).hexdigest()
        cache_key = CacheService.key("rag", q_hash)

        user_msg = ChatMessage(source_id=source_id, user_key=user_key, role="user", content=q_clean)
        db.add(user_msg)

        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            ai_msg = ChatMessage(
                source_id=source_id,
                user_key=user_key,
                role="assistant",
                content=cached["content"],
                citations_json=cached["citations"],
                is_grounded=cached["is_grounded"],
                guardrail_triggered=cached["guardrail_triggered"],
                general_ai_mode=cached["general_ai_mode"],
            )
            db.add(ai_msg)
            await db.commit()
            await db.refresh(ai_msg)
            quota = await self.quota_service.get_status(db, user_key)
            return self._to_response(ai_msg), quota, True

        quota = await self.quota_service.consume_ai_quota(
            db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
        )

        try:
            query_vec = (await self.gemini.embed_texts([q_clean]))[0]
            vector_hits = await self.vector_store.query_chunks(
                query_embedding=query_vec,
                user_key=user_key,
                source_id=source_id,
                top_k=5,
            )

            # Build BM25 candidates over persisted chunks so exact acronyms/formulas rank reliably.
            chunk_rows = await self.study_repo.list_chunks_for_user(db, user_key=user_key, source_id=source_id)
            bm25_corpus = [
                HybridCandidate(
                    chunk_id=chunk.id,
                    source_id=chunk.source_id,
                    text=chunk.text,
                    citation_label=chunk.citation_label,
                )
                for chunk, _ in chunk_rows
            ]
            bm25_ranked = score_bm25(q_clean, bm25_corpus)[:5]
            vector_candidates = [
                HybridCandidate(
                    chunk_id=h.chunk_id,
                    source_id=h.source_id,
                    text=h.text,
                    citation_label=h.citation_label,
                    vector_distance=h.distance,
                )
                for h in vector_hits
            ]

            fused_hits = fuse_reciprocal_rank(vector_ranked=vector_candidates, bm25_ranked=bm25_ranked, top_k=5)
            relevant_hits = [
                h
                for h in fused_hits
                if (h.vector_distance is not None and h.vector_distance <= _MAX_RELEVANT_DISTANCE) or h.bm25_score > 0.75
            ]

            if not relevant_hits and not allow_general_ai:
                answer = _GUARDRAIL_TEXT
                citations: list[str] = []
                is_grounded = False
                guardrail_triggered = True
            else:
                selected = relevant_hits or fused_hits[:3]
                context_str = "\n\n".join(f"{h.citation_label} {h.text}" for h in selected)
                prompt = build_grounded_rag_prompt(
                    question=q_clean,
                    context_blocks=context_str or "No matching lecture chunks.",
                )
                sys_instruction = (
                    GENERAL_RAG_SYSTEM_INSTRUCTION if allow_general_ai else GROUNDED_RAG_SYSTEM_INSTRUCTION
                )
                answer = await self.gemini.generate_text(
                    prompt,
                    system_instruction=sys_instruction,
                    temperature=0.15,
                )
                guardrail_triggered = _GUARDRAIL_TEXT.lower() in answer.lower()
                is_grounded = not guardrail_triggered and bool(relevant_hits)
                citations = list(dict.fromkeys(_CITATION_RE.findall(answer))) or [
                    h.citation_label for h in relevant_hits[:2] if h.citation_label
                ]
        except Exception:
            await db.rollback()
            await self.quota_service.refund_ai_quota(db, user_key=user_key)
            raise

        await self.cache.set_json(
            cache_key,
            {
                "content": answer,
                "citations": citations,
                "is_grounded": is_grounded,
                "guardrail_triggered": guardrail_triggered,
                "general_ai_mode": allow_general_ai,
            },
        )

        ai_msg = ChatMessage(
            source_id=source_id,
            user_key=user_key,
            role="assistant",
            content=answer,
            citations_json=citations,
            is_grounded=is_grounded,
            guardrail_triggered=guardrail_triggered,
            general_ai_mode=allow_general_ai,
        )
        db.add(ai_msg)
        await db.commit()
        await db.refresh(ai_msg)
        return self._to_response(ai_msg), quota, False

    async def semantic_search(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        query: str,
        source_id: str | None = None,
        top_k: int = 8,
    ) -> list[SemanticSearchHit]:
        """Hybrid semantic + BM25 search across all user lectures (0 quota cost, graceful lexical fallback)."""
        q_clean = query.strip()
        if len(q_clean) < 2:
            return []

        chunk_pairs = await self.study_repo.list_chunks_for_user(db, user_key=user_key, source_id=source_id)
        if not chunk_pairs:
            return []

        source_map = {src.id: src for _, src in chunk_pairs}
        corpus = [
            HybridCandidate(
                chunk_id=chunk.id,
                source_id=chunk.source_id,
                text=chunk.text,
                citation_label=chunk.citation_label,
            )
            for chunk, _ in chunk_pairs
        ]
        bm25_ranked = score_bm25(q_clean, corpus)[:top_k]

        vector_candidates: list[HybridCandidate] = []
        mode: str = "lexical"
        if self.gemini.is_configured():
            try:
                q_hash = hashlib.sha256(f"{user_key}:{source_id or 'all'}:{q_clean.lower()}".encode()).hexdigest()
                cache_key = CacheService.key("vec_query", q_hash)
                cached_vec = await self.cache.get_json(cache_key)
                if cached_vec and isinstance(cached_vec.get("embedding"), list):
                    query_vec = cached_vec["embedding"]
                else:
                    query_vec = (await self.gemini.embed_texts([q_clean]))[0]
                    await self.cache.set_json(cache_key, {"embedding": query_vec}, ttl_seconds=3600)

                hits = await self.vector_store.query_chunks(
                    query_embedding=query_vec,
                    user_key=user_key,
                    source_id=source_id,
                    top_k=top_k,
                )
                vector_candidates = [
                    HybridCandidate(
                        chunk_id=h.chunk_id,
                        source_id=h.source_id,
                        text=h.text,
                        citation_label=h.citation_label,
                        vector_distance=h.distance,
                    )
                    for h in hits
                    if h.distance <= 0.80
                ]
                if vector_candidates:
                    mode = "hybrid"
            except Exception:
                mode = "lexical"

        fused = (
            fuse_reciprocal_rank(vector_ranked=vector_candidates, bm25_ranked=bm25_ranked, top_k=top_k)
            if mode == "hybrid"
            else bm25_ranked[:top_k]
        )

        results: list[SemanticSearchHit] = []
        for item in fused:
            src = source_map.get(item.source_id)
            if src is None:
                continue
            snippet = item.text[:220].strip() + ("..." if len(item.text) > 220 else "")
            score = round(item.rrf_score if mode == "hybrid" else item.bm25_score, 4)
            results.append(
                SemanticSearchHit(
                    source_id=src.id,
                    source_title=src.title,
                    source_type=src.source_type,
                    subject=src.subject,
                    citation_label=item.citation_label,
                    snippet=snippet,
                    score=score,
                    search_mode="hybrid" if mode == "hybrid" else "lexical",
                )
            )
        return results

    async def get_history(self, db: AsyncSession, *, user_key: str, source_id: str) -> list[ChatMessageResponse]:
        rows = await self.study_repo.list_chat_history(db, source_id=source_id, user_key=user_key)
        return [self._to_response(row) for row in rows]

    @staticmethod
    def _to_response(row: ChatMessage) -> ChatMessageResponse:
        return ChatMessageResponse(
            id=row.id,
            source_id=row.source_id,
            role=row.role,
            content=row.content,
            citations=list(row.citations_json or []),
            is_grounded=row.is_grounded,
            guardrail_triggered=row.guardrail_triggered,
            general_ai_mode=row.general_ai_mode,
            created_at=row.created_at,
        )
