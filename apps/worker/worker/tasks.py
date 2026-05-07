"""Worker tasks.

Names match the constants in apps/api/app/celery_client.py.
Each task is idempotent and updates the Postgres rows so the API can stream progress.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from rag_core import get_logger
from rag_core.parsers.crawl4ai_parser import CrawlConfig, parse_url_sync

# We import the API's models because the schema is shared between processes.
# This is the one cross-app import; both sides depend on the same Alembic-managed tables.
from app.models import Document, IngestJob

from .celery_app import celery_app, get_pipeline
from .db import get_session

log = get_logger(__name__)


@celery_app.task(name="worker.tasks.parse_and_index", bind=True, max_retries=2)
def parse_and_index(self, document_id: str, job_id: str) -> dict[str, str | int]:
    """Parse a local file (already saved by the API) and index it."""
    doc_uuid = UUID(document_id)
    job_uuid = UUID(job_id)
    pipeline = get_pipeline()

    with get_session() as session:
        job = session.get(IngestJob, job_uuid)
        doc = session.get(Document, doc_uuid)
        if job is None or doc is None:
            return {"status": "missing", "document_id": document_id}
        _start_job(session, job, doc)

        try:
            result = pipeline.ingest_local(Path(doc.source_uri), doc_uuid, title=doc.title)
            _finish_job(
                session, job, doc,
                lang=None, chunk_count=result.chunk_count, status="ready",
            )
            return {"status": "ok", "chunks": result.chunk_count}
        except Exception as e:
            log.exception("parse_and_index_failed", document_id=document_id)
            _fail_job(session, job, doc, error=str(e))
            raise self.retry(exc=e, countdown=10)


@celery_app.task(name="worker.tasks.crawl_and_index", bind=True, max_retries=1)
def crawl_and_index(
    self,
    document_id: str,
    job_id: str,
    url: str,
    depth: int,
    same_domain: bool,
    max_pages: int,
) -> dict[str, object]:
    """Fetch a URL or recursively crawl, indexing each page."""
    root_uuid = UUID(document_id)
    job_uuid = UUID(job_id)
    pipeline = get_pipeline()

    with get_session() as session:
        job = session.get(IngestJob, job_uuid)
        root_doc = session.get(Document, root_uuid)
        if job is None or root_doc is None:
            return {"status": "missing", "document_id": document_id}
        _start_job(session, job, root_doc)

        try:
            cfg = CrawlConfig(depth=depth, same_domain=same_domain, max_pages=max_pages)
            parsed_pages = parse_url_sync(url, cfg)
            if not parsed_pages:
                _fail_job(session, job, root_doc, error="no pages fetched")
                return {"status": "empty"}

            indexed: list[str] = []
            total = len(parsed_pages)
            for i, parsed in enumerate(parsed_pages, start=1):
                if i == 1:
                    target_id = root_uuid
                    if root_doc.title.startswith("Crawl: "):
                        root_doc.title = parsed.title
                else:
                    target_id = uuid4()
                    page_doc = Document(
                        id=target_id,
                        source_type=parsed.source_type.value,
                        source_uri=str(parsed.extra.get("url", url)),
                        title=parsed.title,
                        status="embedding",
                    )
                    session.add(page_doc)
                    session.flush()

                pipeline.ingest_parsed(parsed, target_id)
                indexed.append(str(target_id))

                # Update the root job's progress so SSE consumers see motion.
                job.progress = i / total
                session.commit()

            _finish_job(session, job, root_doc, lang=None, chunk_count=0, status="ready")
            for pid in indexed:
                d = session.get(Document, UUID(pid))
                if d is not None:
                    d.status = "ready"
            session.commit()
            return {"status": "ok", "pages": len(indexed), "ids": indexed}
        except Exception as e:
            log.exception("crawl_and_index_failed", url=url)
            _fail_job(session, job, root_doc, error=str(e))
            raise self.retry(exc=e, countdown=15)


@celery_app.task(name="worker.tasks.delete_document")
def delete_document(document_id: str) -> dict[str, str]:
    """Idempotent secondary cleanup; the API does the primary delete inline."""
    pipeline = get_pipeline()
    pipeline.delete_document(UUID(document_id))
    return {"status": "ok", "document_id": document_id}


def _start_job(session, job: IngestJob, doc: Document) -> None:
    job.state = "running"
    job.started_at = datetime.now(timezone.utc)
    job.progress = 0.0
    doc.status = "parsing"
    session.commit()


def _finish_job(
    session, job: IngestJob, doc: Document,
    *, lang: str | None, chunk_count: int, status: str,
) -> None:
    job.state = "completed"
    job.progress = 1.0
    job.finished_at = datetime.now(timezone.utc)
    if lang and not doc.lang:
        doc.lang = lang
    doc.status = status
    session.commit()


def _fail_job(session, job: IngestJob, doc: Document, *, error: str) -> None:
    job.state = "failed"
    job.error = error[:2000]
    job.finished_at = datetime.now(timezone.utc)
    doc.status = "failed"
    doc.error = error[:2000]
    session.commit()
