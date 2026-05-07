"""Two-stage retrieval: hybrid search (dense + sparse) → cross-encoder rerank.

`Retriever` is the single entry point used by both the API (chat) and eval harness.
"""
from __future__ import annotations

from uuid import UUID

from qdrant_client.models import FieldCondition, Filter, MatchValue

from .config import Settings
from .embedding import Embedder
from .logging import get_logger
from .reranker import Reranker
from .types import Chunk, RetrievedChunk
from .vectorstore import VectorStore

log = get_logger(__name__)


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        reranker: Reranker | None,
        settings: Settings,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._reranker = reranker
        self._settings = settings

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        prefetch: int | None = None,
        document_ids: list[UUID] | None = None,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            return []
        top_k = top_k or self._settings.retrieval_top_k
        prefetch = prefetch or self._settings.retrieval_prefetch
        rerank_enabled = self._settings.rerank_enabled and self._reranker is not None

        embedded = self._embedder.encode_query(query)
        filters = _doc_filter(document_ids)

        # Hybrid stage
        candidates = self._store.query_hybrid(
            dense=embedded.dense,
            sparse=embedded.sparse,
            prefetch_limit=prefetch,
            limit=prefetch if rerank_enabled else top_k,
            filters=filters,
        )
        if not candidates:
            return []

        retrieved = [_to_retrieved(c) for c in candidates]
        log.info("hybrid_retrieved", query_len=len(query), count=len(retrieved))

        if not rerank_enabled:
            return retrieved[:top_k]

        # Rerank stage
        passages = [r.chunk.text for r in retrieved]
        rerank_scores = self._reranker.score(query, passages)  # type: ignore[union-attr]
        for r, s in zip(retrieved, rerank_scores, strict=True):
            r.rerank_score = s
            r.score = s
        retrieved.sort(key=lambda r: r.score, reverse=True)
        log.info("reranked", count=len(retrieved), kept=top_k)
        return retrieved[:top_k]


def _doc_filter(document_ids: list[UUID] | None) -> Filter | None:
    if not document_ids:
        return None
    return Filter(
        should=[
            FieldCondition(key="document_id", match=MatchValue(value=str(d)))
            for d in document_ids
        ]
    )


def _to_retrieved(point: dict) -> RetrievedChunk:
    payload = point["payload"]
    chunk = Chunk(
        id=UUID(point["id"]) if isinstance(point["id"], str) else point["id"],
        document_id=UUID(payload["document_id"]),
        ord=int(payload.get("ord", 0)),
        text=payload.get("text", ""),
        page=payload.get("page"),
        section=payload.get("section"),
        lang=payload.get("lang"),
    )
    return RetrievedChunk(
        chunk=chunk,
        score=float(point["score"]),
        fusion_score=float(point["score"]),
        document_title=payload.get("document_title", ""),
    )
