"""Google Gemini SDK wrapper with system isolation, backoff/jitter, repair, and telemetry."""

import asyncio
import json
import logging
import random
import time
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
    """Singleton-friendly Gemini client encapsulating retries, JSON repair, and token logging."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key else None

    def is_configured(self) -> bool:
        return bool(self._client is not None and "your_gemini_api_key" not in self.settings.gemini_api_key)

    def _require_client(self) -> genai.Client:
        if not self.is_configured() or self._client is None:
            raise AIServiceUnavailableError("GEMINI_API_KEY is not configured.")
        return self._client

    async def _with_backoff(self, operation: str, fn):
        last_exc: Exception | None = None
        for attempt, base_delay in enumerate((0.0, *_RETRY_DELAYS)):
            if base_delay > 0:
                await asyncio.sleep(base_delay + random.uniform(0.0, 0.35))
            started = time.perf_counter()
            try:
                result = await asyncio.to_thread(fn)
                latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                logger.info("llm_call op=%s model=%s latency_ms=%s attempt=%s", operation, self.settings.gemini_model, latency_ms, attempt + 1)
                return result
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                transient = any(tok in msg for tok in ("429", "resource_exhausted", "503", "timeout", "unavailable"))
                if not transient or attempt == len(_RETRY_DELAYS):
                    break
                logger.warning("gemini_transient_retry op=%s attempt=%s error=%s", operation, attempt + 1, exc)
        raise AIServiceUnavailableError(f"Gemini request failed after retries: {last_exc}")

    @staticmethod
    def _log_usage(operation: str, response: object) -> None:
        usage = getattr(response, "usage_metadata", None)
        if usage is not None:
            logger.info(
                "llm_tokens op=%s prompt_tokens=%s output_tokens=%s",
                operation,
                getattr(usage, "prompt_token_count", 0),
                getattr(usage, "candidates_token_count", 0),
            )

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

        return await self._with_backoff("embed_content", _call)

    async def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        """Generate text with strict system instruction isolation and retry/backoff."""
        client = self._require_client()

        def _call():
            res = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    system_instruction=system_instruction,
                ),
            )
            self._log_usage("generate_text", res)
            return (res.text or "").strip()

        return await self._with_backoff("generate_text", _call)

    async def generate_json(
        self,
        prompt: str,
        schema: type[T],
        *,
        system_instruction: str | None = None,
    ) -> T:
        """Generate Pydantic-validated JSON with 1 automatic repair retry on malformed output."""
        client = self._require_client()

        def _call(active_prompt: str) -> str:
            res = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=active_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            self._log_usage("generate_json", res)
            return (res.text or "").strip()

        raw = await self._with_backoff("generate_json", lambda: _call(prompt))
        try:
            return schema.model_validate_json(raw)
        except (ValidationError, json.JSONDecodeError) as first_err:
            logger.warning("gemini_json_repair_triggered error=%s", first_err)
            repair_prompt = (
                "Fix the following JSON so it strictly matches the required schema. "
                "Return ONLY valid JSON with no markdown fences.\n\n"
                f"<broken_json>\n{raw}\n</broken_json>\n\nValidation error:\n{first_err}"
            )
            repaired = await self._with_backoff("generate_json_repair", lambda: _call(repair_prompt))
            try:
                return schema.model_validate_json(repaired)
            except (ValidationError, json.JSONDecodeError) as second_err:
                raise LLMOutputMalformedError(f"Malformed JSON after repair: {second_err}") from second_err
