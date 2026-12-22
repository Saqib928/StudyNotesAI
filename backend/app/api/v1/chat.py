"""Grounded RAG doubt-solver endpoints."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiClient
from app.ai.vector_store import VectorStorePort
from app.api.dependencies import (
    RequestIdentity,
    build_response,
    get_cache_service,
    get_current_identity,
    get_gemini_client,
    get_quota_service,
    get_study_repo,
    get_vector_store,
)
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.repositories.study_repo import StudyRepository
from app.schemas.chat import AskDoubtRequest, ChatMessageResponse
from app.schemas.common import ApiResponse
from app.services.cache_service import CacheService
from app.services.quota_service import QuotaService
from app.services.rag_service import RagService

router = APIRouter(prefix="/chat", tags=["Doubt Solver"])


def get_rag_service(
    settings: Settings = Depends(get_settings),
    cache: CacheService = Depends(get_cache_service),
    quota_service: QuotaService = Depends(get_quota_service),
    gemini: GeminiClient = Depends(get_gemini_client),
    vector_store: VectorStorePort = Depends(get_vector_store),
    study_repo: StudyRepository = Depends(get_study_repo),
) -> RagService:
    return RagService(
        settings=settings,
        cache=cache,
        quota_service=quota_service,
        gemini=gemini,
        vector_store=vector_store,
        study_repo=study_repo,
    )


@router.post("/ask", response_model=ApiResponse[ChatMessageResponse])
async def ask_doubt(
    payload: AskDoubtRequest,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: RagService = Depends(get_rag_service),
) -> ApiResponse[ChatMessageResponse]:
    """Answer student doubts grounded in lecture chunks with citation badges."""
    trace_meta: dict[str, object] = {}
    reply, quota, cached = await service.ask_doubt(
        db,
        user_key=identity.profile.user_key,
        is_guest=identity.profile.is_guest,
        client_ip=identity.client_ip,
        source_id=payload.source_id,
        question=payload.question,
        allow_general_ai=payload.allow_general_ai,
        request_id=getattr(request.state, "request_id", "unknown"),
        trace_out=trace_meta,
    )
    request.state.rag_trace_meta = trace_meta
    return build_response(request, reply, quota=quota, cached=cached)


@router.get("/{source_id}/history", response_model=ApiResponse[list[ChatMessageResponse]])
async def get_chat_history(
    source_id: str,
    request: Request,
    identity: RequestIdentity = Depends(get_current_identity),
    db: AsyncSession = Depends(get_db),
    service: RagService = Depends(get_rag_service),
) -> ApiResponse[list[ChatMessageResponse]]:
    """Retrieve doubt-solver chat history for a lecture."""
    history = await service.get_history(db, user_key=identity.profile.user_key, source_id=source_id)
    return build_response(request, history)
