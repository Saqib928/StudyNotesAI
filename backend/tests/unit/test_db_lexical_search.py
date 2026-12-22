"""Tests for DB-backed lexical search (SQLite FTS5 BM25 triggers, tenant isolation, and scale)."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.study import SourceChunk, StudySource
from app.repositories.study_repo import StudyRepository


@pytest.mark.asyncio
async def test_fts5_triggers_sync_insert_delete_and_enforce_tenant_scope(db_session: AsyncSession) -> None:
    repo = StudyRepository()

    priya_src1 = StudySource(
        user_key="priya-key-001",
        source_type="text",
        title="MIT Distributed Systems",
        subject="CS",
        content_hash="1" * 64,
        raw_text="Raft consensus",
    )
    priya_src2 = StudySource(
        user_key="priya-key-001",
        source_type="text",
        title="Database Internals",
        subject="CS",
        content_hash="2" * 64,
        raw_text="MVCC WAL",
    )
    rahul_src = StudySource(
        user_key="rahul-key-002",
        source_type="text",
        title="Rahul Secret Notes",
        subject="CS",
        content_hash="3" * 64,
        raw_text="AppendEntries secret",
    )
    db_session.add_all([priya_src1, priya_src2, rahul_src])
    await db_session.flush()

    c1 = SourceChunk(
        source_id=priya_src1.id,
        chunk_index=0,
        text="Raft leader replicates commands via AppendEntries RPCs and majority quorums.",
        citation_label="[08:15]",
    )
    c2 = SourceChunk(
        source_id=priya_src2.id,
        chunk_index=0,
        text="Write-ahead logging and AppendEntries replication both ensure durability.",
        citation_label="[Page 3]",
    )
    c_rahul = SourceChunk(
        source_id=rahul_src.id,
        chunk_index=0,
        text="Rahul private AppendEntries study chunk that Priya must never see.",
        citation_label="[Page 1]",
    )
    db_session.add_all([c1, c2, c_rahul])
    await db_session.commit()

    # 1. Priya finds only her own matching chunks (Layer 05 tenant isolation)
    all_priya_hits = await repo.search_lexical_chunks(
        db_session,
        user_key="priya-key-001",
        query="AppendEntries RPC",
        top_k=5,
    )
    assert [h.chunk_id for h in all_priya_hits]
    assert all(h.source_id in {priya_src1.id, priya_src2.id} for h in all_priya_hits)
    assert c_rahul.id not in {h.chunk_id for h in all_priya_hits}

    # 2. exclude_source_id supports cross-lecture tool without scanning all rows
    other_hits = await repo.search_lexical_chunks(
        db_session,
        user_key="priya-key-001",
        query="AppendEntries",
        exclude_source_id=priya_src1.id,
        top_k=5,
    )
    assert [h.source_id for h in other_hits] == [priya_src2.id]

    # 3. Delete trigger removes deleted chunk from FTS5 index automatically
    await db_session.delete(c2)
    await db_session.commit()
    after_delete = await repo.search_lexical_chunks(
        db_session,
        user_key="priya-key-001",
        query="Write-ahead logging",
        top_k=5,
    )
    assert after_delete == []
