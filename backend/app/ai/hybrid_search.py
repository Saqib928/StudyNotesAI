"""Pure-Python BM25 lexical scoring + Reciprocal Rank Fusion (RRF) for Hybrid Semantic Search."""

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "that", "the",
    "this", "to", "was", "were", "what", "when", "where", "which", "who", "why", "with",
})


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer filtering stopwords while keeping technical terms."""
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS]


@dataclass
class HybridCandidate:
    """Candidate chunk evaluated by dense vector search, BM25, or both."""

    chunk_id: str
    source_id: str
    text: str
    citation_label: str
    vector_distance: float | None = None
    bm25_score: float = 0.0
    rrf_score: float = 0.0


def score_bm25(
    query: str,
    corpus: list[HybridCandidate],
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[HybridCandidate]:
    """Score candidate chunks using Okapi BM25 so exact technical terms rank accurately."""
    query_tokens = tokenize(query)
    if not query_tokens or not corpus:
        return []

    tokenized_docs = [tokenize(item.text) for item in corpus]
    avg_len = sum(len(doc) for doc in tokenized_docs) / len(tokenized_docs) or 1.0
    n_docs = len(tokenized_docs)

    doc_freq: Counter[str] = Counter()
    for doc in tokenized_docs:
        doc_freq.update(set(doc))

    scored: list[HybridCandidate] = []
    for item, doc_tokens in zip(corpus, tokenized_docs, strict=False):
        tf = Counter(doc_tokens)
        doc_len = len(doc_tokens)
        score = 0.0
        for term in query_tokens:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            df = doc_freq[term]
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1.0 - b + b * (doc_len / avg_len))
            score += idf * ((freq * (k1 + 1.0)) / denom)
        if score > 0:
            scored.append(
                HybridCandidate(
                    chunk_id=item.chunk_id,
                    source_id=item.source_id,
                    text=item.text,
                    citation_label=item.citation_label,
                    vector_distance=item.vector_distance,
                    bm25_score=score,
                )
            )
    scored.sort(key=lambda c: c.bm25_score, reverse=True)
    return scored


def fuse_reciprocal_rank(
    *,
    vector_ranked: list[HybridCandidate],
    bm25_ranked: list[HybridCandidate],
    rrf_k: int = 60,
    top_k: int = 5,
) -> list[HybridCandidate]:
    """Merge dense semantic hits and BM25 lexical hits using Reciprocal Rank Fusion (RRF)."""
    merged: dict[str, HybridCandidate] = {}

    for rank, item in enumerate(vector_ranked, start=1):
        entry = merged.setdefault(
            item.chunk_id,
            HybridCandidate(
                chunk_id=item.chunk_id,
                source_id=item.source_id,
                text=item.text,
                citation_label=item.citation_label,
                vector_distance=item.vector_distance,
            ),
        )
        entry.vector_distance = item.vector_distance
        entry.rrf_score += 1.0 / (rrf_k + rank)

    for rank, item in enumerate(bm25_ranked, start=1):
        entry = merged.setdefault(
            item.chunk_id,
            HybridCandidate(
                chunk_id=item.chunk_id,
                source_id=item.source_id,
                text=item.text,
                citation_label=item.citation_label,
                vector_distance=item.vector_distance,
                bm25_score=item.bm25_score,
            ),
        )
        entry.bm25_score = item.bm25_score
        entry.rrf_score += 1.0 / (rrf_k + rank)

    ranked = sorted(merged.values(), key=lambda c: c.rrf_score, reverse=True)
    return ranked[:top_k]


def rerank_candidates(
    query: str,
    candidates: list[HybridCandidate],
    *,
    top_k: int = 5,
) -> list[HybridCandidate]:
    """Cross-signal reranker combining RRF score, query-token coverage, and cosine closeness."""
    query_tokens = set(tokenize(query))
    if not candidates:
        return []

    def _rerank_score(item: HybridCandidate) -> float:
        doc_tokens = set(tokenize(item.text))
        coverage = (len(query_tokens & doc_tokens) / len(query_tokens)) if query_tokens else 0.0
        dist_bonus = max(0.0, 1.0 - item.vector_distance) * 0.02 if item.vector_distance is not None else 0.0
        return item.rrf_score + (coverage * 0.03) + dist_bonus

    return sorted(candidates, key=_rerank_score, reverse=True)[:top_k]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length embedding vectors."""
    if not vec_a or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
