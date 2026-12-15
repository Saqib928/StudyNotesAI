"""Pydantic schemas for grounded RAG doubt-solver Q&A."""

from datetime import datetime

from pydantic import BaseModel, Field


class AskDoubtRequest(BaseModel):
    source_id: str = Field(min_length=8, max_length=64)
    question: str = Field(min_length=2, max_length=1000)
    allow_general_ai: bool = False


class ChatMessageResponse(BaseModel):
    id: str
    source_id: str
    role: str
    content: str
    citations: list[str] = Field(default_factory=list)
    is_grounded: bool = True
    guardrail_triggered: bool = False
    general_ai_mode: bool = False
    created_at: datetime
