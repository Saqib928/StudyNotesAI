"""10,000-chunk benchmark comparing old in-Python BM25 scan vs DB-indexed FTS5 lexical search."""

import asyncio
import statistics
import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.ai.hybrid_search import HybridCandidate, score_bm25
from app.core.database import Base
from app.models.study import SourceChunk, StudySource
from app.repositories.study_repo import StudyRepository

_FILLER_TOPICS = (
    "Distributed consensus algorithms require careful handling of network partitions and clock skew.",
    "Cellular respiration converts biochemical energy from nutrients into adenosine triphosphate.",
    "Macroeconomic equilibrium balances aggregate demand with money market liquidity.",
    "TCP congestion control uses slow start and additive increase multiplicative decrease.",
    "Relational databases enforce ACID transactions via write-ahead logging and MVCC.",
)

_QUERIES = (
    "AppendEntries RPC leader election",
    "oxidative phosphorylation proton gradient",
    "monetary policy equilibrium interest",
    "congestion control multiplicative decrease",
    "write ahead logging MVCC transactions",
)


async def run_benchmark(num_chunks: int = 10_000, iterations: int = 25) -> dict[str, float | int]:
    """Seed 10,000 chunks in SQLite + FTS5 and compare legacy Python scan vs DB FTS5 p50/p95."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    repo = StudyRepository()
    user_key = "bench-user-001"

    async with session_factory() as db:
        src = StudySource(
            id=uuid.uuid4().hex,
            user_key=user_key,
            source_type="text",
            title="Large Corpus Benchmark",
            subject="CS",
            content_hash="a" * 64,
            raw_text="benchmark",
        )
        db.add(src)
        await db.flush()

        chunks = [
            SourceChunk(
                id=uuid.uuid4().hex,
                source_id=src.id,
                chunk_index=i,
                text=(
                    f"Chunk {i}: {_FILLER_TOPICS[i % len(_FILLER_TOPICS)]} "
                    + ("Raft uses AppendEntries RPCs for log replication." if i == 4242 else "")
                ),
                citation_label=f"[Page {(i // 10) + 1}]",
            )
            for i in range(num_chunks)
        ]
        db.add_all(chunks)
        await db.commit()

        # Warm up once
        await repo.search_lexical_chunks(db, user_key=user_key, query="AppendEntries RPC", top_k=5)

        fts_latencies: list[float] = []
        legacy_latencies: list[float] = []

        for idx in range(iterations):
            q = _QUERIES[idx % len(_QUERIES)]

            t0 = time.perf_counter()
            hits = await repo.search_lexical_chunks(db, user_key=user_key, query=q, top_k=5)
            fts_latencies.append((time.perf_counter() - t0) * 1000.0)
            assert len(hits) <= 5

            t1 = time.perf_counter()
            all_rows = await repo.list_chunks_for_user(db, user_key=user_key)
            corpus = [
                HybridCandidate(
                    chunk_id=c.id,
                    source_id=c.source_id,
                    text=c.text,
                    citation_label=c.citation_label,
                )
                for c, _ in all_rows
            ]
            _ = score_bm25(q, corpus)[:5]
            legacy_latencies.append((time.perf_counter() - t1) * 1000.0)

    await engine.dispose()

    fts_sorted = sorted(fts_latencies)
    leg_sorted = sorted(legacy_latencies)
    fts_p95 = fts_sorted[int(0.95 * (len(fts_sorted) - 1))]
    leg_p95 = leg_sorted[int(0.95 * (len(leg_sorted) - 1))]
    return {
        "chunks": num_chunks,
        "iterations": iterations,
        "db_fts5_p50_ms": round(statistics.median(fts_sorted), 2),
        "db_fts5_p95_ms": round(fts_p95, 2),
        "legacy_python_p50_ms": round(statistics.median(leg_sorted), 2),
        "legacy_python_p95_ms": round(leg_p95, 2),
        "p95_speedup_x": round(leg_p95 / max(0.01, fts_p95), 1),
    }


if __name__ == "__main__":
    summary = asyncio.run(run_benchmark())
    print(f"10k-Chunk Lexical Benchmark: {summary}")
