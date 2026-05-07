"""Pydantic request/response schemas. Wire format only — ORM lives in models.py."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class IngestUrlRequest(BaseModel):
    url: HttpUrl
    title: str | None = None
    crawl_depth: int = Field(0, ge=0, le=5)
    same_domain: bool = True
    max_pages: int = Field(100, ge=1, le=1000)


class IngestResponse(BaseModel):
    document_id: UUID
    job_id: UUID


class CrawlResponse(BaseModel):
    document_ids: list[UUID]
    job_ids: list[UUID]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: str
    source_uri: str
    title: str
    lang: str | None
    mime: str | None
    size_bytes: int | None
    status: str
    error: str | None
    created_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    state: str
    progress: float
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class ChatRequest(BaseModel):
    message: str
    chat_id: UUID | None = None
