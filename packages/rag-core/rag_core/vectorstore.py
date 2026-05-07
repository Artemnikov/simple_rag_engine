"""Qdrant vector store: collection bootstrap, upsert, hybrid query, deletion.

Collection layout:
- Named dense vector: "dense" (BGE-M3, cosine, 1024d)
- Named sparse vector: "sparse" (BGE-M3 lexical_weights)

Hybrid retrieval uses RRF fusion over both via `query_points` with two prefetches.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    Fusion,
    FusionQuery,
    MatchValue,
    PointStruct,
    Prefetch,
    SparseVector,
    SparseVectorParams,
    VectorParams,
)

from .config import Settings
from .embedding import EmbeddedText, SparseVec
from .logging import get_logger
from .types import Chunk

log = get_logger(__name__)


DENSE_NAME = "dense"
SPARSE_NAME = "sparse"


class VectorStore:
    """Sync Qdrant wrapper. Cheap to construct; one per process."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = QdrantClient(url=settings.qdrant_url, prefer_grpc=False, timeout=60)
        self._collection = settings.qdrant_collection

    @property
    def client(self) -> QdrantClient:
        return self._client

    def bootstrap(self) -> None:
        """Idempotently create the collection with named vectors."""
        try:
            self._client.get_collection(self._collection)
            log.info("collection_exists", collection=self._collection)
            return
        except (UnexpectedResponse, ValueError):
            pass
        log.info("creating_collection", collection=self._collection)
        self._client.create_collection(
            collection_name=self._collection,
            vectors_config={
                DENSE_NAME: VectorParams(
                    size=self._settings.dense_dim, distance=Distance.COSINE
                ),
            },
            sparse_vectors_config={
                SPARSE_NAME: SparseVectorParams(),
            },
        )
        # Payload indexes for efficient filtering
        for field, schema in [
            ("document_id", "keyword"),
            ("lang", "keyword"),
            ("source_type", "keyword"),
        ]:
            self._client.create_payload_index(
                collection_name=self._collection,
                field_name=field,
                field_schema=schema,
            )

    def upsert_chunks(
        self,
        chunks: list[Chunk],
        embeddings: list[EmbeddedText],
        document_title: str,
        source_type: str,
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings length mismatch")
        points = [
            PointStruct(
                id=str(c.id),
                vector={
                    DENSE_NAME: e.dense,
                    SPARSE_NAME: SparseVector(indices=e.sparse.indices, values=e.sparse.values),
                },
                payload={
                    "document_id": str(c.document_id),
                    "document_title": document_title,
                    "source_type": source_type,
                    "ord": c.ord,
                    "text": c.text,
                    "page": c.page,
                    "section": c.section,
                    "lang": c.lang,
                },
            )
            for c, e in zip(chunks, embeddings, strict=True)
        ]
        self._client.upsert(collection_name=self._collection, points=points, wait=True)

    def delete_by_document(self, document_id: UUID) -> None:
        self._client.delete(
            collection_name=self._collection,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="document_id", match=MatchValue(value=str(document_id))
                    )
                ]
            ),
            wait=True,
        )

    def query_hybrid(
        self,
        dense: list[float],
        sparse: SparseVec,
        prefetch_limit: int,
        limit: int,
        filters: Filter | None = None,
    ) -> list[dict[str, Any]]:
        """Run dense+sparse hybrid query with RRF fusion.

        Returns raw point dicts: {id, score, payload}.
        """
        result = self._client.query_points(
            collection_name=self._collection,
            prefetch=[
                Prefetch(
                    query=dense,
                    using=DENSE_NAME,
                    limit=prefetch_limit,
                    filter=filters,
                ),
                Prefetch(
                    query=SparseVector(indices=sparse.indices, values=sparse.values),
                    using=SPARSE_NAME,
                    limit=prefetch_limit,
                    filter=filters,
                ),
            ],
            query=FusionQuery(fusion=Fusion.RRF),
            limit=limit,
            with_payload=True,
        )
        return [
            {"id": p.id, "score": p.score, "payload": p.payload or {}}
            for p in result.points
        ]
