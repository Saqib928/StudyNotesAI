"""VectorStore protocol and non-blocking ChromaDB persistent implementation."""

import asyncio
from dataclasses import dataclass
from typing import Protocol, cast

import chromadb
from chromadb.api.types import Embedding, Include, Metadata

from app.core.config import Settings


@dataclass
class RetrievedChunk:
    """Single vector search hit with source/citation metadata and cosine distance."""

    chunk_id: str
    source_id: str
    text: str
    citation_label: str
    distance: float


class VectorStorePort(Protocol):
    """Dependency-inversion port so ChromaDB can be swapped for pgvector/Qdrant."""

    async def upsert_chunks(
        self,
        *,
        source_id: str,
        user_key: str,
        chunk_ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        citations: list[str],
    ) -> None: ...

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        user_key: str,
        source_id: str | None = None,
        top_k: int = 5,
    ) -> list[RetrievedChunk]: ...

    async def delete_source(self, source_id: str, *, user_key: str | None = None) -> None: ...


class ChromaVectorStore:
    """Thread-offloaded ChromaDB implementation ensuring async FastAPI event loop safety."""

    def __init__(self, settings: Settings) -> None:
        settings.ensure_local_dirs()
        self._client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self._collection = self._client.get_or_create_collection(
            name="studynote_chunks",
            metadata={"hnsw:space": "cosine"},
        )

    def _upsert_sync(
        self,
        source_id: str,
        user_key: str,
        chunk_ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        citations: list[str],
    ) -> None:
        if not chunk_ids:
            return
        metadatas: list[Metadata] = [
            cast(Metadata, {"source_id": source_id, "user_key": user_key, "citation_label": citations[idx]})
            for idx in range(len(chunk_ids))
        ]
        self._collection.upsert(
            ids=chunk_ids,
            documents=texts,
            embeddings=cast(list[Embedding], embeddings),
            metadatas=metadatas,
        )

    async def upsert_chunks(
        self,
        *,
        source_id: str,
        user_key: str,
        chunk_ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        citations: list[str],
    ) -> None:
        """Persist chunk embeddings off the async event loop."""
        await asyncio.to_thread(
            self._upsert_sync,
            source_id,
            user_key,
            chunk_ids,
            texts,
            embeddings,
            citations,
        )

    def _query_sync(
        self,
        query_embedding: list[float],
        user_key: str,
        source_id: str | None,
        top_k: int,
    ) -> list[RetrievedChunk]:
        where_filter: dict = (
            {"$and": [{"source_id": source_id}, {"user_key": user_key}]}
            if source_id
            else {"user_key": user_key}
        )
        results = self._collection.query(
            query_embeddings=cast(list[Embedding], [query_embedding]),
            n_results=top_k,
            where=where_filter,
            include=cast(Include, ["documents", "metadatas", "distances"]),
        )
        ids = (results.get("ids") or [[]])[0]
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        hits: list[RetrievedChunk] = []
        for cid, doc, meta, dist in zip(ids, docs, metas, dists, strict=False):
            meta_dict = meta or {}
            hits.append(
                RetrievedChunk(
                    chunk_id=str(cid),
                    source_id=str(meta_dict.get("source_id", source_id or "")),
                    text=doc,
                    citation_label=str(meta_dict.get("citation_label", "")),
                    distance=float(dist),
                )
            )
        return hits

    async def query_chunks(
        self,
        *,
        query_embedding: list[float],
        user_key: str,
        source_id: str | None = None,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Run cosine similarity search scoped by user_key and optional source_id."""
        return await asyncio.to_thread(self._query_sync, query_embedding, user_key, source_id, top_k)

    async def delete_source(self, source_id: str, *, user_key: str | None = None) -> None:
        """Delete all vectors belonging to a lecture, optionally scoped by user_key."""
        where_filter: dict = (
            {"$and": [{"source_id": source_id}, {"user_key": user_key}]}
            if user_key
            else {"source_id": source_id}
        )
        await asyncio.to_thread(self._collection.delete, where=where_filter)


# Backwards-compatible alias
VectorStore = ChromaVectorStore
