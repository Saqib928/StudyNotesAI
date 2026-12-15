"""Unit tests for BM25 lexical scoring and Reciprocal Rank Fusion (RRF) hybrid search."""

from app.ai.hybrid_search import HybridCandidate, fuse_reciprocal_rank, score_bm25


def test_bm25_ranks_exact_technical_terms_first() -> None:
    corpus = [
        HybridCandidate(chunk_id="c1", source_id="s1", text="General overview of networking.", citation_label="[01:00]"),
        HybridCandidate(
            chunk_id="c2",
            source_id="s1",
            text="Raft uses AppendEntries RPCs and randomized election timeouts.",
            citation_label="[08:15]",
        ),
    ]
    hits = score_bm25("AppendEntries RPC", corpus)
    assert len(hits) == 1
    assert hits[0].chunk_id == "c2"


def test_reciprocal_rank_fusion_boosts_chunks_matching_both_signals() -> None:
    c1 = HybridCandidate(chunk_id="c1", source_id="s1", text="Quorum N/2+1", citation_label="[05:00]", vector_distance=0.12)
    c2 = HybridCandidate(chunk_id="c2", source_id="s1", text="Split-brain leader", citation_label="[09:00]", vector_distance=0.18)

    fused = fuse_reciprocal_rank(
        vector_ranked=[c1, c2],
        bm25_ranked=[c2, c1],
        top_k=2,
    )
    assert len(fused) == 2
    assert fused[0].rrf_score > 0
