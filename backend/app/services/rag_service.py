"""8-Layer Hybrid RAG doubt-solver: Permissions, Guardrails, Semantic Cache, Router, Tools, and Observability."""

import hashlib
import time
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.guardrails import check_input_guardrail, check_output_guardrail
from app.ai.hybrid_search import (
    HybridCandidate,
    fuse_reciprocal_rank,
    rerank_candidates,
)
from app.ai.observability import CacheHitType, RagTraceEvent, observability_store
from app.ai.prompts import (
    GENERAL_RAG_SYSTEM_INSTRUCTION,
    GROUNDED_RAG_SYSTEM_INSTRUCTION,
    build_grounded_rag_prompt,
)
from app.ai.router import estimate_cost_usd, route_doubt_query
from app.ai.tutor_tools import run_tutor_tools
from app.ai.vector_store import RetrievedChunk, VectorStorePort
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models.study import ChatMessage
from app.repositories.study_repo import LexicalSearchHit, StudyRepository
from app.schemas.chat import ChatMessageResponse
from app.schemas.common import QuotaInfo
from app.schemas.source import SemanticSearchHit
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService

_GUARDRAIL_TEXT = "This isn't covered in your uploaded lecture/notes."
_MAX_RELEVANT_DISTANCE = 0.72
_SEARCH_MAX_DISTANCE = 0.80
_FOLLOWUP_PREFIXES = ("it", "that", "this", "they", "those", "why", "how so", "explain again", "elaborate")

TraceModelTier = Literal["small", "primary", "none"]


def _lexical_to_candidates(hits: list[LexicalSearchHit]) -> list[HybridCandidate]:
    return [
        HybridCandidate(
            chunk_id=h.chunk_id,
            source_id=h.source_id,
            text=h.text,
            citation_label=h.citation_label,
            bm25_score=h.bm25_score,
        )
        for h in hits
    ]


def _vector_to_candidates(hits: list[RetrievedChunk], *, max_distance: float | None = None) -> list[HybridCandidate]:
    return [
        HybridCandidate(
            chunk_id=h.chunk_id,
            source_id=h.source_id,
            text=h.text,
            citation_label=h.citation_label,
            vector_distance=h.distance,
        )
        for h in hits
        if max_distance is None or h.distance <= max_distance
    ]


def _elapsed_ms(started_at: float) -> float:
    return round((time.perf_counter() - started_at) * 1000.0, 2)


class RagService:
    """Answers student doubts with 8-layer Hybrid RAG and executes cross-lecture semantic search."""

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
        request_id: str = "unknown",
        trace_out: dict[str, Any] | None = None,
    ) -> tuple[ChatMessageResponse, QuotaInfo, bool]:
        started_total = time.perf_counter()

        # Step 1 (Layer 05 Permissions): verify source belongs to this user_key.
        source = await self.study_repo.get_source(db, source_id=source_id, user_key=user_key)
        if source is None:
            raise NotFoundError("Study source not found.")

        q_raw = question.strip()

        # Step 2 (Layer 06 Input Guardrail): block prompt injection & redact PII before cache/LLM.
        in_guard = check_input_guardrail(q_raw)
        if not in_guard.allowed:
            db.add(ChatMessage(source_id=source_id, user_key=user_key, role="user", content=q_raw))
            ai_msg = ChatMessage(
                source_id=source_id,
                user_key=user_key,
                role="assistant",
                content=in_guard.blocked_reason or _GUARDRAIL_TEXT,
                citations_json=[],
                is_grounded=False,
                guardrail_triggered=True,
                general_ai_mode=allow_general_ai,
            )
            quota = await self.quota_service.get_status(db, user_key)
            return await self._save_and_trace(
                db,
                ai_msg=ai_msg,
                quota=quota,
                cached=False,
                trace_out=trace_out,
                event=RagTraceEvent(
                    request_id=request_id,
                    operation="ask_doubt",
                    cache_hit="miss",
                    model_tier="none",
                    model_name="guardrail_blocked",
                    routing_reason="input_guardrail",
                    input_guardrail_blocked=True,
                    guardrail_flags=in_guard.flags,
                    total_ms=_elapsed_ms(started_total),
                ),
            )

        q_clean = in_guard.sanitized_text
        db.add(ChatMessage(source_id=source_id, user_key=user_key, role="user", content=q_clean))

        # Step 3 (Multi-turn context + exact cache key).
        prior_msgs = await self.study_repo.list_chat_history(db, source_id=source_id, user_key=user_key)
        recent_turns = prior_msgs[-4:]
        history_block = self._format_history_block(recent_turns)
        is_followup = bool(recent_turns) and self._is_followup_query(q_clean)

        cache_scope = q_clean.lower()
        if is_followup:
            last_user = next((m.content for m in reversed(recent_turns) if m.role == "user"), "")
            cache_scope = f"{last_user.lower()}->{cache_scope}"

        q_hash = hashlib.sha256(f"{source.content_hash}:{cache_scope}:{allow_general_ai}".encode()).hexdigest()
        exact_cache_key = CacheService.key("rag", q_hash)

        # Step 4 (Layer 07 Exact Cache - 0 quota cost).
        cached = await self.cache.get_json(exact_cache_key)
        if cached is not None:
            quota = await self.quota_service.get_status(db, user_key)
            return await self._save_and_trace(
                db,
                ai_msg=self._build_cached_assistant_msg(source_id=source_id, user_key=user_key, cached=cached),
                quota=quota,
                cached=True,
                trace_out=trace_out,
                event=RagTraceEvent(
                    request_id=request_id,
                    operation="ask_doubt",
                    cache_hit="exact",
                    model_tier="none",
                    model_name="redis_exact_cache",
                    routing_reason="exact_cache_hit",
                    guardrail_flags=in_guard.flags,
                    total_ms=_elapsed_ms(started_total),
                ),
            )

        quota = await self.quota_service.consume_ai_quota(
            db, user_key=user_key, is_guest=is_guest, client_ip=client_ip
        )

        semantic_bucket_key = CacheService.key("rag_sem", source.content_hash, str(allow_general_ai).lower())
        retrieval_query = self._contextualize_query(q_clean, recent_turns)
        guardrail_flags = list(in_guard.flags)
        retrieval_ms = 0.0
        llm_ms = 0.0
        prompt_tokens = 0
        output_tokens = 0
        model_tier: TraceModelTier = "none"
        model_name = "none"
        routing_reason = "uninitialized"
        cache_hit: CacheHitType = "miss"
        tools_called: list[str] = []
        hallucinated_removed = 0

        try:
            t_ret = time.perf_counter()
            query_vec = (await self.gemini.embed_texts([retrieval_query]))[0]

            # Step 5 (Layer 07 Semantic Cache: reuse answer when cosine similarity >= 0.93).
            if not is_followup:
                sem_cached = await self.cache.get_semantic_match(semantic_bucket_key, query_vec)
                if sem_cached is not None:
                    return await self._save_and_trace(
                        db,
                        ai_msg=self._build_cached_assistant_msg(
                            source_id=source_id, user_key=user_key, cached=sem_cached
                        ),
                        quota=quota,
                        cached=True,
                        trace_out=trace_out,
                        event=RagTraceEvent(
                            request_id=request_id,
                            operation="ask_doubt",
                            cache_hit="semantic",
                            model_tier="none",
                            model_name="redis_semantic_cache",
                            routing_reason="semantic_cache_hit",
                            guardrail_flags=guardrail_flags,
                            retrieval_ms=_elapsed_ms(t_ret),
                            total_ms=_elapsed_ms(started_total),
                        ),
                    )

            # Step 6 (Layer 03 Hybrid RAG + Layer 04 Agentic Tools).
            reranked_hits, relevant_hits = await self._retrieve_source_chunks(
                db,
                user_key=user_key,
                source_id=source_id,
                retrieval_query=retrieval_query,
                query_vec=query_vec,
            )
            tool_results = await run_tutor_tools(
                db,
                study_repo=self.study_repo,
                user_key=user_key,
                source_id=source_id,
                question=q_clean,
            )
            tools_called = [t.tool_name for t in tool_results]
            retrieval_ms = _elapsed_ms(t_ret)

            if not relevant_hits and not tool_results and not allow_general_ai:
                answer = _GUARDRAIL_TEXT
                citations: list[str] = []
                is_grounded = False
                guardrail_triggered = True
                model_tier = "none"
                model_name = "retrieval_threshold_guard"
                routing_reason = "out_of_domain_refusal"
            else:
                # Step 7 (Layer 07 Model Router + LLM Generation + Layer 06 Output Guardrail).
                selected = relevant_hits or reranked_hits[:3]
                context_parts = [f"{h.citation_label} {h.text}" for h in selected]
                context_parts.extend(t.context_block for t in tool_results)

                decision = route_doubt_query(
                    q_clean,
                    settings=self.settings,
                    context_chunk_count=len(selected),
                    allow_general_ai=allow_general_ai,
                    has_history=bool(recent_turns),
                    tools_used=bool(tool_results),
                )
                model_tier = decision.tier
                model_name = decision.model_name
                routing_reason = decision.reason

                prompt = build_grounded_rag_prompt(
                    question=q_clean,
                    context_blocks="\n\n".join(context_parts) or "No matching lecture chunks.",
                    history_block=history_block,
                )
                sys_instruction = (
                    GENERAL_RAG_SYSTEM_INSTRUCTION if allow_general_ai else GROUNDED_RAG_SYSTEM_INSTRUCTION
                )

                t_llm = time.perf_counter()
                raw_answer, prompt_tokens, output_tokens = await self._call_llm(
                    prompt=prompt,
                    system_instruction=sys_instruction,
                    model_override=decision.model_name,
                )
                llm_ms = _elapsed_ms(t_llm)

                allowed_cites = {h.citation_label for h in selected if h.citation_label}
                for tool_res in tool_results:
                    allowed_cites.update(tool_res.citations)

                out_guard = check_output_guardrail(
                    raw_answer,
                    allowed_citations=allowed_cites,
                    allow_general_ai=allow_general_ai,
                )
                answer = out_guard.sanitized_text
                guardrail_flags.extend(out_guard.flags)
                hallucinated_removed = len(out_guard.hallucinated_citations)

                guardrail_triggered = _GUARDRAIL_TEXT.lower() in answer.lower()
                is_grounded = not guardrail_triggered and (bool(relevant_hits) or bool(tool_results))
                citations = out_guard.verified_citations or (
                    [h.citation_label for h in relevant_hits[:2] if h.citation_label] if is_grounded else []
                )
        except Exception:
            await db.rollback()
            await self.quota_service.refund_ai_quota(db, user_key=user_key)
            raise

        payload_to_cache = {
            "content": answer,
            "citations": citations,
            "is_grounded": is_grounded,
            "guardrail_triggered": guardrail_triggered,
            "general_ai_mode": allow_general_ai,
        }
        await self.cache.set_json(exact_cache_key, payload_to_cache)
        if not is_followup:
            await self.cache.store_semantic_entry(semantic_bucket_key, query_vec, payload_to_cache)

        est_cost = (
            estimate_cost_usd(tier=model_tier, prompt_tokens=prompt_tokens, output_tokens=output_tokens)
            if model_tier in ("small", "primary")
            else 0.0
        )

        # Step 8 (Layer 08 Observability + Persist reply).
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
        return await self._save_and_trace(
            db,
            ai_msg=ai_msg,
            quota=quota,
            cached=False,
            trace_out=trace_out,
            event=RagTraceEvent(
                request_id=request_id,
                operation="ask_doubt",
                cache_hit=cache_hit,
                model_tier=model_tier,
                model_name=model_name,
                routing_reason=routing_reason,
                tools_called=tools_called,
                input_guardrail_blocked=False,
                guardrail_flags=guardrail_flags,
                hallucinated_citations_removed=hallucinated_removed,
                retrieval_ms=retrieval_ms,
                llm_ms=llm_ms,
                total_ms=_elapsed_ms(started_total),
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
                estimated_cost_usd=est_cost,
            ),
        )

    async def semantic_search(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        query: str,
        source_id: str | None = None,
        top_k: int = 8,
    ) -> list[SemanticSearchHit]:
        """Hybrid semantic + DB-backed lexical search across all user lectures (0 quota cost)."""
        q_clean = query.strip()
        if len(q_clean) < 2:
            return []

        lexical_hits = await self.study_repo.search_lexical_chunks(
            db,
            user_key=user_key,
            query=q_clean,
            source_id=source_id,
            top_k=top_k,
        )
        bm25_ranked = _lexical_to_candidates(lexical_hits)
        source_meta: dict[str, tuple[str, str, str]] = {
            h.source_id: (h.source_title, h.source_type, h.subject) for h in lexical_hits
        }

        vector_candidates = await self._search_vector_candidates(
            user_key=user_key, query=q_clean, source_id=source_id, top_k=top_k
        )
        mode: Literal["hybrid", "lexical"] = "hybrid" if vector_candidates else "lexical"

        fused = (
            rerank_candidates(
                q_clean,
                fuse_reciprocal_rank(vector_ranked=vector_candidates, bm25_ranked=bm25_ranked, top_k=top_k),
                top_k=top_k,
            )
            if mode == "hybrid"
            else bm25_ranked[:top_k]
        )
        if not fused:
            return []

        missing_ids = {item.source_id for item in fused if item.source_id not in source_meta}
        if missing_ids:
            extra_sources = await self.study_repo.list_sources_by_ids(db, user_key=user_key, source_ids=missing_ids)
            for sid, src in extra_sources.items():
                source_meta[sid] = (src.title, src.source_type, src.subject)

        results: list[SemanticSearchHit] = []
        for item in fused:
            meta = source_meta.get(item.source_id)
            if meta is None:
                continue
            title, src_type, subject = meta
            snippet = item.text[:220].strip() + ("..." if len(item.text) > 220 else "")
            score = round(item.rrf_score if mode == "hybrid" else item.bm25_score, 4)
            results.append(
                SemanticSearchHit(
                    source_id=item.source_id,
                    source_title=title,
                    source_type=src_type,
                    subject=subject,
                    citation_label=item.citation_label,
                    snippet=snippet,
                    score=score,
                    search_mode=mode,
                )
            )
        return results

    async def get_history(self, db: AsyncSession, *, user_key: str, source_id: str) -> list[ChatMessageResponse]:
        rows = await self.study_repo.list_chat_history(db, source_id=source_id, user_key=user_key)
        return [self._to_response(row) for row in rows]

    async def _retrieve_source_chunks(
        self,
        db: AsyncSession,
        *,
        user_key: str,
        source_id: str,
        retrieval_query: str,
        query_vec: list[float],
    ) -> tuple[list[HybridCandidate], list[HybridCandidate]]:
        vector_hits = await self.vector_store.query_chunks(
            query_embedding=query_vec, user_key=user_key, source_id=source_id, top_k=5
        )
        lexical_hits = await self.study_repo.search_lexical_chunks(
            db, user_key=user_key, query=retrieval_query, source_id=source_id, top_k=5
        )
        fused = fuse_reciprocal_rank(
            vector_ranked=_vector_to_candidates(vector_hits),
            bm25_ranked=_lexical_to_candidates(lexical_hits),
            top_k=6,
        )
        reranked = rerank_candidates(retrieval_query, fused, top_k=5)
        relevant = [
            h
            for h in reranked
            if (h.vector_distance is not None and h.vector_distance <= _MAX_RELEVANT_DISTANCE) or h.bm25_score > 0.75
        ]
        return reranked, relevant

    async def _search_vector_candidates(
        self,
        *,
        user_key: str,
        query: str,
        source_id: str | None,
        top_k: int,
    ) -> list[HybridCandidate]:
        """Embed query (with Redis cache) and fetch vector matches; fall back cleanly to lexical on failure."""
        if not self.gemini.is_configured():
            return []
        try:
            q_hash = hashlib.sha256(f"{user_key}:{source_id or 'all'}:{query.lower()}".encode()).hexdigest()
            cache_key = CacheService.key("vec_query", q_hash)
            cached_vec = await self.cache.get_json(cache_key)
            if cached_vec and isinstance(cached_vec.get("embedding"), list):
                query_vec = cached_vec["embedding"]
            else:
                query_vec = (await self.gemini.embed_texts([query]))[0]
                await self.cache.set_json(cache_key, {"embedding": query_vec}, ttl_seconds=3600)

            hits = await self.vector_store.query_chunks(
                query_embedding=query_vec, user_key=user_key, source_id=source_id, top_k=top_k
            )
            return _vector_to_candidates(hits, max_distance=_SEARCH_MAX_DISTANCE)
        except Exception:
            return []

    async def _save_and_trace(
        self,
        db: AsyncSession,
        *,
        ai_msg: ChatMessage,
        quota: QuotaInfo,
        cached: bool,
        trace_out: dict[str, Any] | None,
        event: RagTraceEvent,
    ) -> tuple[ChatMessageResponse, QuotaInfo, bool]:
        db.add(ai_msg)
        await db.commit()
        await db.refresh(ai_msg)
        observability_store.record(event)
        if trace_out is not None:
            trace_out["cache_type"] = event.cache_hit
            trace_out["model_tier"] = event.model_tier
            trace_out["latency_ms"] = event.total_ms
        return self._to_response(ai_msg), quota, cached

    async def _call_llm(
        self,
        *,
        prompt: str,
        system_instruction: str,
        model_override: str,
    ) -> tuple[str, int, int]:
        """Call telemetry-aware Gemini generation while staying compatible with minimal test mocks."""
        telemetry_fn = getattr(self.gemini, "generate_text_with_telemetry", None)
        if callable(telemetry_fn):
            return await telemetry_fn(
                prompt,
                system_instruction=system_instruction,
                temperature=0.15,
                model_override=model_override,
            )
        text = await self.gemini.generate_text(
            prompt,
            system_instruction=system_instruction,
            temperature=0.15,
        )
        return text, 0, 0

    @staticmethod
    def _is_followup_query(question: str) -> bool:
        lower = question.lower().strip()
        words = lower.split()
        return len(words) <= 6 or any(lower.startswith(prefix + " ") or lower == prefix for prefix in _FOLLOWUP_PREFIXES)

    @staticmethod
    def _contextualize_query(question: str, recent_turns: list[ChatMessage]) -> str:
        if not recent_turns or not RagService._is_followup_query(question):
            return question
        last_user = next((m.content for m in reversed(recent_turns) if m.role == "user"), "")
        return f"{last_user} {question}".strip() if last_user else question

    @staticmethod
    def _format_history_block(recent_turns: list[ChatMessage]) -> str | None:
        if not recent_turns:
            return None
        return "\n".join(f"{m.role.upper()}: {m.content[:300]}" for m in recent_turns)

    @staticmethod
    def _build_cached_assistant_msg(
        *,
        source_id: str,
        user_key: str,
        cached: dict[str, Any],
    ) -> ChatMessage:
        return ChatMessage(
            source_id=source_id,
            user_key=user_key,
            role="assistant",
            content=cached["content"],
            citations_json=cached["citations"],
            is_grounded=cached["is_grounded"],
            guardrail_triggered=cached["guardrail_triggered"],
            general_ai_mode=cached["general_ai_mode"],
        )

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
