from types import SimpleNamespace

import pytest

from app.ai.gemini_client import GeminiClient
from app.core.config import Settings


@pytest.mark.asyncio
async def test_embed_texts_passes_batch_contents_to_gemini() -> None:
    texts = ["first text", "second text"]
    response = SimpleNamespace(
        embeddings=[SimpleNamespace(values=[0.1]), SimpleNamespace(values=[0.2])]
    )

    class FakeModels:
        def embed_content(self, *, model: str, contents: list[str]) -> SimpleNamespace:
            assert model == "gemini-embedding-001"
            assert contents == texts
            return response

    class FakeClient:
        models = FakeModels()

    gemini = GeminiClient(Settings(gemini_api_key=""))
    gemini._client = FakeClient()

    assert await gemini.embed_texts(texts) == [[0.1], [0.2]]
