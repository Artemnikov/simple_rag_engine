"""High-level orchestration: parse → chunk → embed → upsert (ingest); retrieve → generate (ask).

`RagPipeline` composes the building blocks. App and worker both consume this.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from .chunking import chunk_document
from .config import Settings
from .embedding import Embedder
from .generator import Generator, GeneratorEvent
from .logging import get_logger
from .parsers import ParseResult
from .parsers.crawl4ai_parser import CrawlConfig
from .parsers.dispatcher import parse_local, parse_remote
from .reranker import Reranker
from .retrieval import Retriever
from .types import Chunk, SourceType
from .vectorstore import VectorStore

log = get_logger(__name__)


@dataclass
class IngestResult:
    document_id: UUID
    title: str
    source_type: SourceType
    chunk_count: int


class RagPipeline:
    def __init__(
        self,
        settings: Settings,
        *,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        reranker: Reranker | None = None,
    ) -> None:
        self._settings = settings
        self._embedder = embedder or Embedder(settings)
        self._store = store or VectorStore(settings)
        self._reranker = (
            reranker if reranker is not None
            else (Reranker(settings) if settings.rerank_enabled else None)
        )
        self._retriever = Retriever(self._embedder, self._store, self._reranker, settings)
        self._generator = Generator(settings)

    @property
    def store(self) -> VectorStore:
        return self._store

    @property
    def retriever(self) -> Retriever:
        return self._retriever

    @property
    def generator(self) -> Generator:
        return self._generator

    def bootstrap(self) -> None:
        self._store.bootstrap()

    def warm_models(self) -> None:
        """Force-load embedder + reranker weights so the first real request is fast."""
        self._embedder.encode_query("warmup")
        if self._reranker is not None:
            self._reranker.score("warmup", ["a"])

    # ---- Ingestion ----

    def ingest_local(self, path: Path, document_id: UUID, *, title: str | None = None) -> IngestResult:
        parsed = parse_local(path, self._settings, title=title)
        return self._ingest_one(parsed, document_id)

    def ingest_url(
        self,
        url: str,
        document_id: UUID,
        *,
        crawl: CrawlConfig | None = None,
    ) -> list[IngestResult]:
        """For a single URL returns one result; for a recursive crawl, one per page.

        For recursive crawls the caller is responsible for creating a Document row
        per yielded page (the worker handles that).
        """
        results = parse_remote(url, crawl=crawl)
        if not results:
            return []
        if len(results) == 1:
            return [self._ingest_one(results[0], document_id)]
        # Caller must allocate per-page document_ids; we delegate that contract
        raise ValueError("multi-page crawls require per-page document_ids; use ingest_parsed()")

    def ingest_parsed(self, parsed: ParseResult, document_id: UUID) -> IngestResult:
        """Use when the caller has already obtained ParseResult(s) (e.g. multi-page crawl)."""
        return self._ingest_one(parsed, document_id)

    def _ingest_one(self, parsed: ParseResult, document_id: UUID) -> IngestResult:
        chunks = chunk_document(parsed, document_id, self._settings)
        if not chunks:
            return IngestResult(document_id, parsed.title, parsed.source_type, 0)
        embeddings = self._embedder.encode_passages([c.text for c in chunks])
        self._store.upsert_chunks(
            chunks=chunks,
            embeddings=embeddings,
            document_title=parsed.title,
            source_type=parsed.source_type.value,
        )
        log.info(
            "ingested",
            document_id=str(document_id),
            title=parsed.title,
            chunks=len(chunks),
        )
        return IngestResult(document_id, parsed.title, parsed.source_type, len(chunks))

    def delete_document(self, document_id: UUID) -> None:
        self._store.delete_by_document(document_id)

    # ---- Query ----

    async def ask(self, query: str) -> AsyncIterator[GeneratorEvent]:
        rewritten = await self._generator.rewrite_query(query)
        retrieved = self._retriever.retrieve(rewritten)
        async for event in self._generator.generate_stream(query, retrieved):
            yield event

    async def answer(self, query: str) -> dict:
        """Non-streaming variant for eval/scripts. Returns contexts alongside the answer
        so the caller can score retrieval and generation separately."""
        rewritten = await self._generator.rewrite_query(query)
        retrieved = self._retriever.retrieve(rewritten)
        contexts = [r.chunk.text for r in retrieved]
        text = ""
        citations = []
        async for ev in self._generator.generate_stream(query, retrieved):
            if ev.kind == "token" and ev.text:
                text += ev.text
            elif ev.kind == "citations" and ev.citations:
                citations = ev.citations
            elif ev.kind == "done" and ev.answer:
                text = ev.answer.text
            elif ev.kind == "error":
                text = ""
                break
        return {"answer": text, "contexts": contexts, "citations": citations, "retrieved": retrieved}

    def chunks_to_index(self, parsed: ParseResult, document_id: UUID) -> list[Chunk]:
        """Test/inspection helper: just chunking, no embedding."""
        return chunk_document(parsed, document_id, self._settings)
