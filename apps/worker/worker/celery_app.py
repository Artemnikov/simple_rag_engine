"""Celery application + global resources (RagPipeline, DB session maker).

Heavy resources are loaded lazily on the first task — Celery may pre-fork workers,
so we want each fork to load its own copy.
"""
from __future__ import annotations

from celery import Celery
from celery.signals import worker_process_init

from rag_core import RagPipeline, get_settings, setup_logging

from .db import init_db


def make_celery() -> Celery:
    settings = get_settings()
    setup_logging(settings.log_level)
    app = Celery("rag-worker", broker=settings.redis_url, backend=settings.redis_url)
    app.conf.task_default_queue = "ingest"
    app.conf.task_acks_late = True
    app.conf.worker_max_tasks_per_child = 200
    app.conf.task_track_started = True
    app.conf.broker_connection_retry_on_startup = True
    return app


celery_app = make_celery()


_pipeline: RagPipeline | None = None


def get_pipeline() -> RagPipeline:
    global _pipeline
    if _pipeline is None:
        settings = get_settings()
        _pipeline = RagPipeline(settings)
        _pipeline.bootstrap()
        _pipeline.warm_models()
    return _pipeline


@worker_process_init.connect
def _on_worker_init(**_: object) -> None:
    settings = get_settings()
    init_db(settings)
    # Force pipeline construction so the first task isn't slow.
    get_pipeline()


# Import tasks at module load so the @celery_app.task decorators register them.
# Celery only knows about tasks that have been imported into this process.
from . import tasks  # noqa: E402,F401
