from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.ai.gemini_client import GeminiClient
from app.core.config import Settings


@pytest.mark.asyncio
async def test_embed_texts_passes_texts_to_gemini_unchanged(test_settings: Settings) -> None:
    texts = ["first passage", "second passage"]
    embed_content = Mock(return_value=SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2])]))
    client = GeminiClient(test_settings)
    client._client = SimpleNamespace(models=SimpleNamespace(embed_content=embed_content))  # type: ignore[assignment]

    embeddings = await client.embed_texts(texts)

    assert embed_content.call_args.kwargs["contents"] == texts
    assert embeddings == [[0.1, 0.2]]
