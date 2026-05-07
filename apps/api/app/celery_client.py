"""Celery client used by the API to enqueue worker tasks.

The API never imports worker code — tasks are referenced by string name. The worker
registers them under matching names. Keeps the two apps loosely coupled.
"""
from __future__ import annotations

from celery import Celery

from rag_core import Settings

PARSE_AND_INDEX = "worker.tasks.parse_and_index"
CRAWL_AND_INDEX = "worker.tasks.crawl_and_index"
DELETE_DOCUMENT = "worker.tasks.delete_document"


def make_celery(settings: Settings) -> Celery:
    app = Celery("rag-api", broker=settings.redis_url, backend=settings.redis_url)
    app.conf.task_default_queue = "ingest"
    app.conf.task_acks_late = True
    app.conf.broker_connection_retry_on_startup = True
    return app
