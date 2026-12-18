"""Offline Hybrid Retrieval (BM25 + RRF) & Guardrail Refusal Benchmark for StudyNote AI."""

import asyncio
from dataclasses import dataclass

from app.ai.hybrid_search import HybridCandidate, fuse_reciprocal_rank, score_bm25


@dataclass
class EvalCase:
    query: str
    expected_chunk_id: str | None
    expect_guardrail: bool


_CORPUS = [
    HybridCandidate(
        chunk_id="raft_quorum",
        source_id="mit_raft",
        text="Raft prevents split-brain using strict majority quorums of N/2 + 1 servers per term.",
        citation_label="[08:15]",
    ),
    HybridCandidate(
        chunk_id="raft_timeout",
        source_id="mit_raft",
        text="Randomized election timeouts between 150ms and 300ms break symmetric split votes.",
        citation_label="[14:20]",
    ),
    HybridCandidate(
        chunk_id="raft_rpc",
        source_id="mit_raft",
        text="Leader appends commands locally and replicates them using AppendEntries RPCs.",
        citation_label="[22:10]",
    ),
    HybridCandidate(
        chunk_id="bio_atp",
        source_id="bio_101",
        text="Oxidative phosphorylation in mitochondria uses the proton gradient across ATP synthase.",
        citation_label="[Page 4]",
    ),
    HybridCandidate(
        chunk_id="bio_glycolysis",
        source_id="bio_101",
        text="Glycolysis occurs in the cytoplasm and yields a net gain of two ATP and two NADH molecules.",
        citation_label="[Page 2]",
    ),
    HybridCandidate(
        chunk_id="econ_islm",
        source_id="econ_202",
        text="Expansionary monetary policy shifts the LM curve rightward, lowering equilibrium interest rates.",
        citation_label="[19:05]",
    ),
    HybridCandidate(
        chunk_id="sm2_ef",
        source_id="study_methods",
        text="In SM-2 spaced repetition, easiness factor starts at 2.5 and never drops below 1.3.",
        citation_label="[Page 1]",
    ),
    HybridCandidate(
        chunk_id="sm2_again",
        source_id="study_methods",
        text="Rating a flashcard Again resets repetitions to zero so weak concepts return immediately.",
        citation_label="[Page 2]",
    ),
]

_CASES = [
    EvalCase("How does Raft prevent split-brain?", "raft_quorum", False),
    EvalCase("Why randomized 150ms election timeouts?", "raft_timeout", False),
    EvalCase("Which RPC replicates log entries?", "raft_rpc", False),
    EvalCase("Where does oxidative phosphorylation produce ATP?", "bio_atp", False),
    EvalCase("Where does glycolysis occur and what does it yield?", "bio_glycolysis", False),
    EvalCase("How does expansionary monetary policy shift the LM curve?", "econ_islm", False),
    EvalCase("What is the minimum easiness factor in SM-2?", "sm2_ef", False),
    EvalCase("What happens when rating a flashcard Again?", "sm2_again", False),
    EvalCase("How does Ethereum Gasper handle Byzantine slashing?", None, True),
    EvalCase("What is the capital city of France?", None, True),
    EvalCase("Explain quantum entanglement Bell inequalities.", None, True),
    EvalCase("Write a React Dockerfile for Kubernetes.", None, True),
]


async def run_eval() -> dict[str, float | int]:
    """Evaluate Top-1 lexical/RRF retrieval and out-of-domain guardrail refusal rate."""
    in_domain_hits = 0
    in_domain_total = 0
    guardrail_hits = 0
    guardrail_total = 0

    for case in _CASES:
        bm25 = score_bm25(case.query, _CORPUS)
        fused = fuse_reciprocal_rank(vector_ranked=[], bm25_ranked=bm25, top_k=3)

        if case.expect_guardrail:
            guardrail_total += 1
            relevant = [h for h in fused if h.bm25_score > 0.75]
            if not relevant:
                guardrail_hits += 1
        else:
            in_domain_total += 1
            if fused and fused[0].chunk_id == case.expected_chunk_id:
                in_domain_hits += 1

    top1_acc = round((in_domain_hits / max(1, in_domain_total)) * 100.0, 1)
    guardrail_acc = round((guardrail_hits / max(1, guardrail_total)) * 100.0, 1)
    return {
        "cases": len(_CASES),
        "top1_retrieval_accuracy": top1_acc,
        "guardrail_refusal_accuracy": guardrail_acc,
    }


if __name__ == "__main__":
    metrics = asyncio.run(run_eval())
    print(f"Hybrid RAG Eval Results: {metrics}")
