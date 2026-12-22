"""Layer 07 Model Router: routes simple queries to 'small' (low-cost) tier and complex synthesis to primary."""

import re
from dataclasses import dataclass
from typing import Literal

from app.core.config import Settings

ModelTier = Literal["small", "primary"]

_COMPLEX_INTENT_RE = re.compile(
    r"\b(?:compare|contrast|derive|proof|prove|step[- ]by[- ]step|trade[- ]?offs?|why\s+does|how\s+do\s+.+\s+relate|summarize\s+all|across\s+lectures|difference\s+between)\b",
    re.IGNORECASE,
)

# Approximate blended USD cost per 1M tokens for observability cost-savings estimates
_COST_PER_1M_TOKENS: dict[ModelTier, float] = {
    "small": 0.10,
    "primary": 0.35,
}


@dataclass(frozen=True)
class RoutingDecision:
    """Selected model tier, model identifier, and deterministic routing rationale."""

    tier: ModelTier
    model_name: str
    reason: str


def route_doubt_query(
    question: str,
    *,
    settings: Settings,
    context_chunk_count: int,
    allow_general_ai: bool,
    has_history: bool,
    tools_used: bool = False,
) -> RoutingDecision:
    """Route simple single-fact questions to the small/cheap model and complex synthesis to primary."""
    small_model = settings.gemini_small_model
    primary_model = settings.gemini_model

    if allow_general_ai:
        return RoutingDecision(tier="primary", model_name=primary_model, reason="general_ai_enabled")
    if tools_used:
        return RoutingDecision(tier="primary", model_name=primary_model, reason="agentic_tool_synthesis")
    if _COMPLEX_INTENT_RE.search(question):
        return RoutingDecision(tier="primary", model_name=primary_model, reason="complex_reasoning_intent")
    if len(question.split()) > 18 or context_chunk_count > 3 or has_history:
        return RoutingDecision(tier="primary", model_name=primary_model, reason="multi_chunk_or_multi_turn")

    return RoutingDecision(tier="small", model_name=small_model, reason="simple_fact_lookup")


def estimate_cost_usd(*, tier: ModelTier, prompt_tokens: int, output_tokens: int) -> float:
    """Estimate request cost in USD for Layer 08 observability."""
    rate = _COST_PER_1M_TOKENS[tier]
    return round(((prompt_tokens + output_tokens) / 1_000_000.0) * rate, 6)
