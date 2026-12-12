"""Grounded RAG doubt-solver with strict 'Not in Lecture' guardrail and inline citations."""

import hashlib
import re
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.prompts import build_grounded_rag_prompt
from app.ai.vector_store import VectorStore
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models.study import ChatMessage, StudySource
from app.schemas.chat import ChatMessageResponse
from app.schemas.common import QuotaInfo
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService

_CITATION_RE = re.compile(r"\[(?:\d{1,2}:\d{2}(?::\d{2})?|Page\s+\d+)\]")
_GUARDRAIL_TEXT = "This isn't covered in your uploaded lecture/notes."
_MAX_RELEVANT_DISTANCE = 0.72


class RagService:
    """Answers student doubts grounded in lecture chunks with citation extraction."""

    def __init__(
        self,
        settings: Settings,
        cache: CacheService,
        quota_service: QuotaService,
        gemini: GeminiClient,
        vector_store: VectorStore,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.quota_service = quota_service
        self.gemini = gemini
        self.vector_store = vector_store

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
        source = (
            await db.execute(
                select(StudySource).where(StudySource.id == source_id, StudySource.user_key == user_key)
            )
        ).scalar_one_or_none()
        if source is None:
            raise NotFoundError("Study source not found.")

        q_clean = question.strip()
        q_hash = hashlib.sha256(f"{source.content_hash}:{q_clean.lower()}:{allow_general_ai}".encode("utf-8")).hexdigest()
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

        query_vec = (await self.gemini.embed_texts([q_clean]))[0]
        hits = self.vector_store.query_chunks(source_id=source_id, query_embedding=query_vec, top_k=5)

        relevant_hits = [h for h in hits if h.distance <= _MAX_RELEVANT_DISTANCE]
        if not relevant_hits and not allow_general_ai:
            answer = _GUARDRAIL_TEXT
            citations: list[str] = []
            is_grounded = False
            guardrail_triggered = True
        else:
            context_str = "\n\n".join(f"{h.citation_label} {h.text}" for h in (relevant_hits or hits[:3]))
            prompt = build_grounded_rag_prompt(
                question=q_clean,
                context_blocks=context_str or "No matching lecture chunks.",
                allow_general_ai=allow_general_ai,
            )
            answer = await self.gemini.generate_text(prompt, temperature=0.15)
            guardrail_triggered = _GUARDRAIL_TEXT.lower() in answer.lower()
            is_grounded = not guardrail_triggered and bool(relevant_hits)
            citations = list(dict.fromkeys(_CITATION_RE.findall(answer))) or [
                h.citation_label for h in relevant_hits[:2] if h.citation_label
            ]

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

    async def get_history(self, db: AsyncSession, *, user_key: str, source_id: str) -> list[ChatMessageResponse]:
        rows = (
            await db.execute(
                select(ChatMessage)
                .where(ChatMessage.source_id == source_id, ChatMessage.user_key == user_key)
                .order_by(ChatMessage.created_at.asc())
            )
        ).scalars().all()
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
