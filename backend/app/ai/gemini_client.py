"""Google Gemini SDK wrapper with schema constraint stripping, model fallback, repair, and telemetry."""

import asyncio
import json
import logging
import random
import time
from typing import Any, TypeVar, cast

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import AIServiceUnavailableError, LLMOutputMalformedError

logger = logging.getLogger("studynote.gemini")
T = TypeVar("T", bound=BaseModel)

_RETRY_DELAYS = (0.5, 1.5, 3.0)
_FALLBACK_MODELS = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite")
_STRIPPED_SCHEMA_KEYS = frozenset({"minLength", "maxLength", "minItems", "maxItems"})


def strip_schema_constraints(node: Any) -> Any:
    """Remove length/array-size bounds that cause Gemini finite-state grammar overflow."""
    if isinstance(node, dict):
        return {k: strip_schema_constraints(v) for k, v in node.items() if k not in _STRIPPED_SCHEMA_KEYS}
    if isinstance(node, list):
        return [strip_schema_constraints(item) for item in node]
    return node


class GeminiClient:
    """Singleton Gemini client encapsulating retries, model fallback, JSON repair, and telemetry."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key else None

    def is_configured(self) -> bool:
        return self._client is not None and "your_gemini_api_key" not in self.settings.gemini_api_key

    def _require_client(self) -> genai.Client:
        if not self.is_configured() or self._client is None:
            raise AIServiceUnavailableError("GEMINI_API_KEY is not configured.")
        return self._client

    def _candidate_models(self, model_override: str | None = None) -> list[str]:
        seen: list[str] = []
        for candidate in (model_override, self.settings.gemini_model, *_FALLBACK_MODELS):
            if candidate and candidate not in seen:
                seen.append(candidate)
        return seen

    async def _with_backoff(self, operation: str, fn, *, model_override: str | None = None):
        models = self._candidate_models(model_override)
        last_exc: Exception | None = None
        for attempt, base_delay in enumerate((0.0, *_RETRY_DELAYS)):
            if base_delay > 0:
                await asyncio.sleep(base_delay + random.uniform(0.0, 0.25))
            active_model = models[min(attempt, len(models) - 1)]
            started = time.perf_counter()
            try:
                result = await asyncio.wait_for(asyncio.to_thread(fn, active_model), timeout=35.0)
                latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
                logger.info("llm_call op=%s model=%s latency_ms=%s attempt=%s", operation, active_model, latency_ms, attempt + 1)
                return result
            except Exception as exc:
                last_exc = exc
                msg = str(exc).lower()
                transient = any(tok in msg for tok in ("429", "resource_exhausted", "503", "timeout", "unavailable", "404"))
                if not transient or attempt == len(_RETRY_DELAYS):
                    break
                logger.warning("gemini_retry op=%s model=%s attempt=%s error=%s", operation, active_model, attempt + 1, exc)
        raise AIServiceUnavailableError(f"Gemini request failed after retries: {last_exc}")

    @staticmethod
    def _extract_usage(operation: str, response: object) -> tuple[int, int]:
        usage = getattr(response, "usage_metadata", None)
        prompt_toks = int(getattr(usage, "prompt_token_count", 0) or 0) if usage is not None else 0
        output_toks = int(getattr(usage, "candidates_token_count", 0) or 0) if usage is not None else 0
        if usage is not None:
            logger.info("llm_tokens op=%s prompt_tokens=%s output_tokens=%s", operation, prompt_toks, output_toks)
        return prompt_toks, output_toks

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of text chunks."""
        if not texts:
            return []
        client = self._require_client()

        def _call(_model: str):
            res = client.models.embed_content(
                model=self.settings.gemini_embedding_model,
                contents=cast(Any, texts),
            )
            return [list(emb.values or []) for emb in (res.embeddings or [])]

        return await self._with_backoff("embed_content", _call)

    async def generate_text_with_telemetry(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        model_override: str | None = None,
    ) -> tuple[str, int, int]:
        """Generate text with model routing override and return (text, prompt_tokens, output_tokens)."""
        client = self._require_client()

        def _call(active_model: str):
            res = client.models.generate_content(
                model=active_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    system_instruction=system_instruction,
                ),
            )
            prompt_toks, output_toks = self._extract_usage("generate_text", res)
            return (res.text or "").strip(), prompt_toks, output_toks

        return await self._with_backoff("generate_text", _call, model_override=model_override)

    async def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.2,
        model_override: str | None = None,
    ) -> str:
        """Generate text with strict system instruction isolation and retry/fallback."""
        text, _, _ = await self.generate_text_with_telemetry(
            prompt,
            system_instruction=system_instruction,
            temperature=temperature,
            model_override=model_override,
        )
        return text

    async def generate_json(
        self,
        prompt: str,
        schema: type[T],
        *,
        system_instruction: str | None = None,
        model_override: str | None = None,
        temperature: float = 0.2,
    ) -> T:
        """Generate Pydantic-validated JSON using simplified Gemini grammar + 1-shot repair."""
        client = self._require_client()
        gemini_schema = strip_schema_constraints(schema.model_json_schema())

        def _call(active_model: str, active_prompt: str) -> str:
            res = client.models.generate_content(
                model=active_model,
                contents=active_prompt,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=gemini_schema,
                ),
            )
            self._extract_usage("generate_json", res)
            return (res.text or "").strip()

        raw = await self._with_backoff(
            "generate_json",
            lambda m: _call(m, prompt),
            model_override=model_override,
        )
        try:
            return schema.model_validate_json(raw)
        except (ValidationError, json.JSONDecodeError) as first_err:
            logger.warning("gemini_json_repair_triggered error=%s", first_err)
            repair_prompt = (
                "Fix the following JSON so it strictly matches the required schema. "
                "Return ONLY valid JSON with no markdown fences.\n\n"
                f"<broken_json>\n{raw}\n</broken_json>\n\nValidation error:\n{first_err}"
            )
            repaired = await self._with_backoff(
                "generate_json_repair",
                lambda m: _call(m, repair_prompt),
            )
            try:
                return schema.model_validate_json(repaired)
            except (ValidationError, json.JSONDecodeError) as second_err:
                raise LLMOutputMalformedError(f"Malformed JSON after repair: {second_err}") from second_err
