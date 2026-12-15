"""Google Gemini SDK wrapper with exponential backoff, jitter, and 1-shot JSON repair."""

import asyncio
import json
import logging
import random
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AIServiceUnavailableError, LLMOutputMalformedError

logger = logging.getLogger("studynote.gemini")
T = TypeVar("T", bound=BaseModel)

_RETRY_DELAYS = (1.0, 2.0, 4.0)


class GeminiClient:
    """Encapsulates Gemini structured generation, text generation, and embeddings."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key else None

    def _require_client(self) -> genai.Client:
        if self._client is None or "your_gemini_api_key" in self.settings.gemini_api_key:
            raise AIServiceUnavailableError("GEMINI_API_KEY is not configured.")
        return self._client

    async def _with_backoff(self, fn):
        last_exc: Exception | None = None
        for attempt, base_delay in enumerate((0.0, *_RETRY_DELAYS)):
            if base_delay > 0:
                jitter = random.uniform(0.0, 0.35)
                await asyncio.sleep(base_delay + jitter)
            try:
                return await asyncio.to_thread(fn)
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                transient = any(tok in msg for tok in ("429", "resource_exhausted", "503", "timeout", "unavailable"))
                if not transient or attempt == len(_RETRY_DELAYS):
                    break
                logger.warning("gemini_transient_retry attempt=%s error=%s", attempt + 1, exc)
        raise AIServiceUnavailableError(f"Gemini request failed after retries: {last_exc}")

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of text chunks."""
        if not texts:
            return []
        client = self._require_client()

        def _call():
            res = client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=texts,
            )
            return [list(emb.values) for emb in res.embeddings]

        return await self._with_backoff(_call)

    async def generate_text(self, prompt: str, *, temperature: float = 0.2) -> str:
        """Generate grounded plain text with retry/backoff."""
        client = self._require_client()

        def _call():
            res = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=temperature),
            )
            return (res.text or "").strip()

        return await self._with_backoff(_call)

    async def generate_json(self, prompt: str, schema: type[T]) -> T:
        """Generate Pydantic-validated JSON with 1 automatic repair retry on malformed output."""
        client = self._require_client()

        def _call(active_prompt: str) -> str:
            res = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=active_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            return (res.text or "").strip()

        raw = await self._with_backoff(lambda: _call(prompt))
        try:
            return schema.model_validate_json(raw)
        except (ValidationError, json.JSONDecodeError) as first_err:
            logger.warning("gemini_json_repair_triggered error=%s", first_err)
            repair_prompt = (
                "Fix the following JSON so it strictly matches the required schema. "
                "Return ONLY valid JSON with no markdown fences.\n\n"
                f"Broken JSON:\n{raw}\n\nValidation error:\n{first_err}"
            )
            repaired = await self._with_backoff(lambda: _call(repair_prompt))
            try:
                return schema.model_validate_json(repaired)
            except (ValidationError, json.JSONDecodeError) as second_err:
                raise LLMOutputMalformedError(f"Malformed JSON after repair: {second_err}") from second_err
