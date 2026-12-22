"""Layer 08 Observability: structured RAG pipeline traces, latency percentiles, cache/router/guardrail stats."""

import json
import logging
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Literal

logger = logging.getLogger("studynote.observability")

CacheHitType = Literal["exact", "semantic", "miss"]


@dataclass
class RagTraceEvent:
    """Structured per-request trace capturing all 8 architectural layers."""

    request_id: str
    operation: str
    cache_hit: CacheHitType
    model_tier: Literal["small", "primary", "none"]
    model_name: str
    routing_reason: str
    tools_called: list[str] = field(default_factory=list)
    input_guardrail_blocked: bool = False
    guardrail_flags: list[str] = field(default_factory=list)
    hallucinated_citations_removed: int = 0
    retrieval_ms: float = 0.0
    llm_ms: float = 0.0
    total_ms: float = 0.0
    prompt_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    timestamp_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class ObservabilityStore:
    """Thread-safe bounded ring buffer aggregating live RAG telemetry and cost/cache KPIs."""

    def __init__(self, max_events: int = 500) -> None:
        self._events: deque[RagTraceEvent] = deque(maxlen=max_events)
        self._lock = Lock()

    def record(self, event: RagTraceEvent) -> None:
        with self._lock:
            self._events.append(event)
        logger.info("rag_trace %s", json.dumps(asdict(event), separators=(",", ":")))

    def summary(self) -> dict[str, object]:
        with self._lock:
            events = list(self._events)

        total = len(events)
        if total == 0:
            return {
                "total_requests": 0,
                "cache_hit_rate_pct": 0.0,
                "cache_breakdown": {"exact": 0, "semantic": 0, "miss": 0},
                "router_breakdown": {"small": 0, "primary": 0, "none": 0},
                "guardrail_blocks": 0,
                "hallucinated_citations_caught": 0,
                "tool_invocations": 0,
                "p50_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "recent_traces": [],
            }

        latencies = sorted(e.total_ms for e in events)
        p50 = latencies[int(0.50 * (total - 1))]
        p95 = latencies[int(0.95 * (total - 1))]

        exact_hits = sum(1 for e in events if e.cache_hit == "exact")
        semantic_hits = sum(1 for e in events if e.cache_hit == "semantic")
        misses = total - exact_hits - semantic_hits

        small_calls = sum(1 for e in events if e.model_tier == "small")
        primary_calls = sum(1 for e in events if e.model_tier == "primary")
        none_calls = sum(1 for e in events if e.model_tier == "none")

        return {
            "total_requests": total,
            "cache_hit_rate_pct": round(((exact_hits + semantic_hits) / total) * 100.0, 1),
            "cache_breakdown": {"exact": exact_hits, "semantic": semantic_hits, "miss": misses},
            "router_breakdown": {"small": small_calls, "primary": primary_calls, "none": none_calls},
            "guardrail_blocks": sum(1 for e in events if e.input_guardrail_blocked),
            "hallucinated_citations_caught": sum(e.hallucinated_citations_removed for e in events),
            "tool_invocations": sum(len(e.tools_called) for e in events),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "total_tokens": sum(e.prompt_tokens + e.output_tokens for e in events),
            "estimated_cost_usd": round(sum(e.estimated_cost_usd for e in events), 6),
            "recent_traces": [asdict(e) for e in events[-10:]],
        }


observability_store = ObservabilityStore()
