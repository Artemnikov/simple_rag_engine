"""FastAPI application factory.

Lifespan responsibilities:
- load Settings
- structured logging
- bring up DB engine
- bootstrap Qdrant collection (idempotent)
- pre-load embedder + reranker (so first request isn't a cold start)
- wire Celery client used by routes
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rag_core import RagPipeline, get_logger, get_settings, setup_logging

from .celery_client import make_celery
from .db import dispose_db, init_db
from .deps import set_celery, set_pipeline
from .routes import chat, ingest, jobs, library, originals

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging(settings.log_level)
    log.info("api_startup", model=settings.openai_model)

    init_db(settings)

    pipeline = RagPipeline(settings)
    pipeline.bootstrap()
    # Warm models in a thread so we don't block the event loop, but await them
    # to avoid first-request latency spikes.
    await asyncio.to_thread(pipeline.warm_models)
    set_pipeline(pipeline)

    set_celery(make_celery(settings))

    log.info("api_ready")
    try:
        yield
    finally:
        log.info("api_shutdown")
        await dispose_db()


def create_app() -> FastAPI:
    app = FastAPI(title="Document RAG", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(ingest.router)
    app.include_router(library.router)
    app.include_router(jobs.router)
    app.include_router(chat.router)
    app.include_router(originals.router)

    @app.get("/health", tags=["meta"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
