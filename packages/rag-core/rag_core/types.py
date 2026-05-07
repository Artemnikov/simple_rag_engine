"""Domain types shared across the RAG pipeline.

Stable boundary between parsers, indexer, retriever, and generator.
"""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    PDF = "pdf"
    OFFICE = "office"           # docx / pptx / xlsx
    HTML = "html"               # static html / md
    URL = "url"                 # single fetched page
    CRAWL = "crawl"             # recursive crawl
    AUDIO = "audio"
    VIDEO = "video"
    IMAGE = "image"
    TEXT = "text"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PARSING = "parsing"
    EMBEDDING = "embedding"
    READY = "ready"
    FAILED = "failed"


class Document(BaseModel):
    """A logical source: one uploaded file, one URL, or one crawl root."""
    id: UUID
    source_type: SourceType
    source_uri: str             # file path, URL, or crawl root
    title: str
    lang: str | None = None
    mime: str | None = None
    size_bytes: int | None = None
    status: DocumentStatus = DocumentStatus.PENDING
    created_at: datetime
    error: str | None = None


class Chunk(BaseModel):
    """One retrievable unit. `id` is shared between Postgres and Qdrant."""
    id: UUID
    document_id: UUID
    ord: int                    # 0-based order within document
    text: str
    page: int | None = None     # for paged formats
    section: str | None = None  # heading path, e.g. "Methods > Setup"
    char_start: int | None = None
    char_end: int | None = None
    token_count: int | None = None
    lang: str | None = None
    extra: dict[str, str | int | float | None] = Field(default_factory=dict)


class Citation(BaseModel):
    """A reference resolved from `[n]` markers emitted by the LLM."""
    n: int                      # marker index in answer text
    chunk_id: UUID
    document_id: UUID
    title: str
    snippet: str                # short preview of chunk text
    page: int | None = None
    section: str | None = None


class RagAnswer(BaseModel):
    """Final answer envelope. `text` contains `[n]` markers; `citations` resolves them."""
    text: str
    citations: list[Citation]
    used_chunk_ids: list[UUID]
    model: str


class RetrievedChunk(BaseModel):
    """Chunk + retrieval scores (post-fusion, post-rerank)."""
    chunk: Chunk
    score: float                # final score (rerank score if reranked, else fusion score)
    fusion_score: float | None = None
    rerank_score: float | None = None
    document_title: str
