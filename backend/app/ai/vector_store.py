"""Local persistent ChromaDB vector store wrapper with metadata filtering."""

from dataclasses import dataclass
from typing import cast

import chromadb
from chromadb.api.types import Embedding, Metadata

from app.core.config import Settings


@dataclass
class RetrievedChunk:
    """Single vector search hit with citation metadata and distance score."""

    text: str
    citation_label: str
    distance: float


class VectorStore:
    """Encapsulates ChromaDB operations so vector backend remains swappable."""

    def __init__(self, settings: Settings) -> None:
        settings.ensure_local_dirs()
        self._client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self._collection = self._client.get_or_create_collection(
            name="studynote_chunks",
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_chunks(
        self,
        *,
        source_id: str,
        chunk_ids: list[str],
        texts: list[str],
        embeddings: list[list[float]],
        citations: list[str],
    ) -> None:
        """Index chunk embeddings tagged by source_id and citation label."""
        if not chunk_ids:
            return
        metadatas: list[Metadata] = [
            cast(Metadata, {"source_id": source_id, "citation_label": citations[idx]})
            for idx in range(len(chunk_ids))
        ]
        self._collection.upsert(
            ids=chunk_ids,
            documents=texts,
            embeddings=cast(list[Embedding], embeddings),
            metadatas=metadatas,
        )

    def query_chunks(
        self,
        *,
        source_id: str,
        query_embedding: list[float],
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        """Retrieve top-k relevant chunks filtered strictly to one lecture."""
        results = self._collection.query(
            query_embeddings=cast(list[Embedding], [query_embedding]),
            n_results=top_k,
            where={"source_id": source_id},
            include=["documents", "metadatas", "distances"],
        )
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        hits: list[RetrievedChunk] = []
        for doc, meta, dist in zip(docs, metas, dists, strict=False):
            hits.append(
                RetrievedChunk(
                    text=doc,
                    citation_label=str((meta or {}).get("citation_label", "")),
                    distance=float(dist),
                )
            )
        return hits

    def delete_source(self, source_id: str) -> None:
        """Remove all indexed vectors belonging to a deleted lecture."""
        self._collection.delete(where={"source_id": source_id})
