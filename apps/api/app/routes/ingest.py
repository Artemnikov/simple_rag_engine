"""Ingestion endpoints.

POST /ingest/file  — upload one file → enqueue parse_and_index task
POST /ingest/url   — single URL or recursive crawl → enqueue crawl_and_index task

Both create the Document + IngestJob rows synchronously; actual parsing happens in
the worker. The client polls (or streams) the job to know when ingestion is done.
"""
from __future__ import annotations

import mimetypes
from pathlib import PurePosixPath

from fastapi import APIRouter, File, HTTPException, UploadFile

from rag_core import SourceType
from rag_core.parsers.dispatcher import detect_source_type

from ..celery_client import CRAWL_AND_INDEX, PARSE_AND_INDEX
from ..deps import CeleryDep, SessionDep, SettingsDep
from ..models import Document, IngestJob
from ..schemas import CrawlResponse, IngestResponse, IngestUrlRequest
from ..storage import save_upload

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/file", response_model=IngestResponse)
async def ingest_file(
    settings: SettingsDep,
    session: SessionDep,
    celery: CeleryDep,
    file: UploadFile = File(...),
) -> IngestResponse:
    if not file.filename:
        raise HTTPException(400, "filename required")
    content = await file.read()
    if not content:
        raise HTTPException(400, "empty file")

    source_type = detect_source_type(PurePosixPath(file.filename))
    mime, _ = mimetypes.guess_type(file.filename)

    doc = Document(
        source_type=source_type.value,
        source_uri=file.filename,
        title=file.filename,
        mime=mime or file.content_type,
        size_bytes=len(content),
        status="pending",
    )
    session.add(doc)
    await session.flush()

    save_upload(settings.data_dir, doc.id, file.filename, content)
    doc.source_uri = str((settings.data_dir / "originals" / str(doc.id) / file.filename).as_posix())

    job = IngestJob(document_id=doc.id, state="queued")
    session.add(job)
    await session.commit()

    celery.send_task(PARSE_AND_INDEX, args=[str(doc.id), str(job.id)])
    return IngestResponse(document_id=doc.id, job_id=job.id)


@router.post("/url", response_model=IngestResponse | CrawlResponse)
async def ingest_url(
    payload: IngestUrlRequest,
    settings: SettingsDep,
    session: SessionDep,
    celery: CeleryDep,
) -> IngestResponse | CrawlResponse:
    if payload.crawl_depth == 0:
        source_type = SourceType.URL
        doc = Document(
            source_type=source_type.value,
            source_uri=str(payload.url),
            title=payload.title or str(payload.url),
            status="pending",
        )
        session.add(doc)
        await session.flush()
        job = IngestJob(document_id=doc.id, state="queued")
        session.add(job)
        await session.commit()
        celery.send_task(
            CRAWL_AND_INDEX,
            args=[str(doc.id), str(job.id), str(payload.url), 0, payload.same_domain, payload.max_pages],
        )
        return IngestResponse(document_id=doc.id, job_id=job.id)

    # Recursive crawl: a single root document represents the crawl; per-page docs
    # are created by the worker as it discovers pages (we only know the count later).
    doc = Document(
        source_type=SourceType.CRAWL.value,
        source_uri=str(payload.url),
        title=payload.title or f"Crawl: {payload.url}",
        status="pending",
    )
    session.add(doc)
    await session.flush()
    job = IngestJob(document_id=doc.id, state="queued")
    session.add(job)
    await session.commit()
    celery.send_task(
        CRAWL_AND_INDEX,
        args=[
            str(doc.id),
            str(job.id),
            str(payload.url),
            payload.crawl_depth,
            payload.same_domain,
            payload.max_pages,
        ],
    )
    return CrawlResponse(document_ids=[doc.id], job_ids=[job.id])
