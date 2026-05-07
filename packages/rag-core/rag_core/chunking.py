"""Structure-aware chunking via Docling's HybridChunker.

The chunker is tokenizer-aligned with BGE-M3 so chunks fit the embedder's max length
without truncation. Chunks are contextualized with their heading path, then post-
processed into our `Chunk` type with stable UUIDs, language tags, and ordering.
"""
from __future__ import annotations

from threading import Lock
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from .config import Settings
from .logging import get_logger
from .parsers import ParseResult
from .types import Chunk

if TYPE_CHECKING:
    from docling_core.transforms.chunker.hybrid_chunker import HybridChunker

log = get_logger(__name__)


_chunker: "HybridChunker | None" = None
_chunker_lock = Lock()


def _get_chunker(settings: Settings) -> HybridChunker:
    global _chunker
    if _chunker is not None:
        return _chunker
    with _chunker_lock:
        if _chunker is None:
            from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
            from docling_core.transforms.chunker.tokenizer.huggingface import (
                HuggingFaceTokenizer,
            )
            from transformers import AutoTokenizer

            tokenizer = HuggingFaceTokenizer(
                tokenizer=AutoTokenizer.from_pretrained(
                    settings.embedding_model,
                    cache_dir=str(settings.model_cache_dir),
                ),
                max_tokens=settings.chunk_max_tokens,
            )
            _chunker = HybridChunker(tokenizer=tokenizer, merge_peers=True)
            log.info("chunker_loaded", max_tokens=settings.chunk_max_tokens)
    return _chunker


def chunk_document(
    parsed: ParseResult,
    document_id: UUID,
    settings: Settings,
) -> list[Chunk]:
    """Split a parsed document into retrievable Chunks."""
    chunker = _get_chunker(settings)
    raw_chunks = list(chunker.chunk(parsed.docling_doc))
    if not raw_chunks:
        log.warning("no_chunks_produced", document_id=str(document_id), title=parsed.title)
        return []

    doc_lang = parsed.lang or _detect_lang(_first_text(raw_chunks))
    chunks: list[Chunk] = []
    for ord_, raw in enumerate(raw_chunks):
        text = chunker.contextualize(raw)
        if not text.strip():
            continue
        meta = _extract_meta(raw)
        chunks.append(
            Chunk(
                id=uuid4(),
                document_id=document_id,
                ord=ord_,
                text=text,
                page=meta.get("page"),
                section=meta.get("section"),
                lang=doc_lang,
                token_count=meta.get("token_count"),
            )
        )
    log.info(
        "chunks_built",
        document_id=str(document_id),
        count=len(chunks),
        lang=doc_lang,
    )
    return chunks


def _first_text(raw_chunks: list[Any]) -> str:
    parts: list[str] = []
    for c in raw_chunks[:3]:
        t = getattr(c, "text", "") or ""
        if t:
            parts.append(t)
        if sum(len(p) for p in parts) > 400:
            break
    return " ".join(parts)[:1000]


def _extract_meta(raw_chunk: Any) -> dict[str, Any]:
    """Pull page number and heading path from a Docling DocChunk's meta."""
    out: dict[str, Any] = {}
    meta = getattr(raw_chunk, "meta", None)
    if meta is None:
        return out
    headings = getattr(meta, "headings", None)
    if headings:
        out["section"] = " > ".join(h for h in headings if h)
    items = getattr(meta, "doc_items", None) or []
    for it in items:
        prov = getattr(it, "prov", None) or []
        for p in prov:
            page = getattr(p, "page_no", None)
            if page is not None:
                out["page"] = int(page)
                return out
    return out


def _detect_lang(text: str) -> str | None:
    if not text.strip():
        return None
    try:
        from langdetect import DetectorFactory, detect
        DetectorFactory.seed = 0
        return detect(text)
    except Exception:
        return None
