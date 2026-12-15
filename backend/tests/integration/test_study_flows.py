"""Integration tests for notes generation, grounded RAG guardrail, SM-2 review, and backup."""

from collections.abc import AsyncGenerator

import fakeredis.aioredis
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.vector_store import RetrievedChunk
from app.api.dependencies import get_cache_service, get_quota_service
from app.api.v1.chat import get_rag_service
from app.api.v1.flashcards import get_flashcard_service
from app.api.v1.notes import get_notes_service
from app.api.v1.sources import get_ingest_service
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.main import create_app
from app.repositories.quota_repo import QuotaRepository
from app.schemas.note import NoteSection, StudyNotesPayload
from app.services.cache_service import CacheService
from app.services.flashcard_service import FlashcardService, _GeneratedCard, _GeneratedDeck
from app.services.ingest_service import IngestService
from app.services.notes_service import NotesService
from app.services.quota_service import QuotaService
from app.services.rag_service import RagService


class _MockGemini:
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3] for _ in texts]

    async def generate_text(self, prompt: str, *, temperature: float = 0.2) -> str:
        return "Raft prevents split-brain using majority quorums [08:15]."

    async def generate_json(self, prompt: str, schema):
        if schema is StudyNotesPayload:
            return StudyNotesPayload(
                subject="Distributed Systems",
                lecture_title="Raft Consensus",
                exam_mode="quick_revision",
                sections=[
                    NoteSection(
                        topic_heading="Leader Election",
                        time_ref="[08:15]",
                        key_points=["Majority quorums ensure one leader per term."],
                        highlighted_phrases=["Majority quorums"],
                        definition_or_formula="N/2 + 1",
                        exam_tip="Mention randomized timeouts (150ms-300ms).",
                    )
                ],
            )
        return _GeneratedDeck(
            cards=[
                _GeneratedCard(
                    question="Why does Raft use randomized timeouts?",
                    answer="To avoid repeated split votes during leader election.",
                    citation_label="[08:15]",
                )
            ]
        )


class _MockVectorStore:
    def __init__(self) -> None:
        self.return_far_distance = False

    def upsert_chunks(self, **kwargs) -> None:
        return None

    def query_chunks(self, *, source_id: str, query_embedding: list[float], top_k: int = 5) -> list[RetrievedChunk]:
        dist = 0.95 if self.return_far_distance else 0.15
        return [RetrievedChunk(text="Raft requires N/2+1 quorums.", citation_label="[08:15]", distance=dist)]

    def delete_source(self, source_id: str) -> None:
        return None


@pytest.mark.asyncio
async def test_full_study_pipeline_and_guardrail(
    test_settings: Settings,
    db_session: AsyncSession,
    fake_redis: fakeredis.aioredis.FakeRedis,
) -> None:
    app = create_app()
    cache = CacheService(redis=fake_redis)
    quota_service = QuotaService(settings=test_settings, repo=QuotaRepository(redis=fake_redis))
    mock_gemini = _MockGemini()
    mock_vec = _MockVectorStore()

    async def override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_cache_service] = lambda: cache
    app.dependency_overrides[get_quota_service] = lambda: quota_service
    app.dependency_overrides[get_ingest_service] = lambda: IngestService(
        settings=test_settings,
        cache=cache,
        quota_service=quota_service,
        gemini=mock_gemini,  # type: ignore[arg-type]
        vector_store=mock_vec,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_notes_service] = lambda: NotesService(
        settings=test_settings,
        cache=cache,
        quota_service=quota_service,
        gemini=mock_gemini,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_rag_service] = lambda: RagService(
        settings=test_settings,
        cache=cache,
        quota_service=quota_service,
        gemini=mock_gemini,  # type: ignore[arg-type]
        vector_store=mock_vec,  # type: ignore[arg-type]
    )
    app.dependency_overrides[get_flashcard_service] = lambda: FlashcardService(
        cache=cache,
        quota_service=quota_service,
        gemini=mock_gemini,  # type: ignore[arg-type]
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Ingest pasted text (1 quota used -> 39 remaining)
        ingest_res = await client.post(
            "/api/v1/sources/ingest",
            json={
                "source_type": "text",
                "title": "Raft Lecture",
                "subject": "Distributed Systems",
                "raw_text": "Raft consensus requires majority quorums of N/2+1 servers and randomized election timeouts.",
            },
        )
        assert ingest_res.status_code == 200
        source_id = ingest_res.json()["data"]["id"]
        assert ingest_res.json()["meta"]["quota"]["remaining"] == 39

        # 2. Generate notes (1 quota used -> 38 remaining); second call hits cache (0 quota)
        notes_res = await client.post(
            "/api/v1/notes/generate",
            json={"source_id": source_id, "exam_mode": "quick_revision"},
        )
        assert notes_res.status_code == 200
        assert notes_res.json()["meta"]["quota"]["remaining"] == 38
        cached_notes = await client.post(
            "/api/v1/notes/generate",
            json={"source_id": source_id, "exam_mode": "quick_revision"},
        )
        assert cached_notes.json()["meta"]["cached"] is True
        assert cached_notes.json()["meta"]["quota"]["remaining"] == 38

        # 3. Grounded doubt-solver & Not-in-lecture guardrail
        rag_res = await client.post(
            "/api/v1/chat/ask",
            json={"source_id": source_id, "question": "How does Raft prevent split-brain?"},
        )
        assert rag_res.status_code == 200
        assert rag_res.json()["data"]["is_grounded"] is True
        assert "[08:15]" in rag_res.json()["data"]["citations"]

        mock_vec.return_far_distance = True
        guard_res = await client.post(
            "/api/v1/chat/ask",
            json={"source_id": source_id, "question": "What is Ethereum Gasper?"},
        )
        assert guard_res.status_code == 200
        assert guard_res.json()["data"]["guardrail_triggered"] is True
        assert "isn't covered" in guard_res.json()["data"]["content"].lower()

        # 4. Generate flashcards + submit SM-2 review + export backup
        cards_res = await client.post("/api/v1/flashcards/generate", json={"source_id": source_id, "count": 5})
        assert cards_res.status_code == 200
        card_id = cards_res.json()["data"][0]["id"]

        review_res = await client.post(f"/api/v1/flashcards/{card_id}/review", json={"rating": "Good"})
        assert review_res.status_code == 200
        assert review_res.json()["data"]["repetitions"] == 1
        assert review_res.json()["data"]["interval_days"] == 1

        backup_res = await client.get("/api/v1/backup/export")
        assert backup_res.status_code == 200
        assert len(backup_res.json()["data"]["sources"]) == 1

    app.dependency_overrides.clear()
