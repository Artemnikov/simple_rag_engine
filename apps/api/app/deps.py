"""FastAPI dependency providers.

Process-wide singletons (settings, pipeline, celery client) are constructed in the
app lifespan and exposed via these getters; per-request dependencies (db session)
go through the AsyncSession-yielding deps in db.py.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from celery import Celery
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from rag_core import RagPipeline, Settings, get_settings

from .db import get_session

_pipeline: RagPipeline | None = None
_celery: Celery | None = None


def set_pipeline(pipeline: RagPipeline) -> None:
    global _pipeline
    _pipeline = pipeline


def set_celery(celery: Celery) -> None:
    global _celery
    _celery = celery


def provide_settings() -> Settings:
    return get_settings()


def provide_pipeline() -> RagPipeline:
    if _pipeline is None:
        raise RuntimeError("RagPipeline not initialized")
    return _pipeline


def provide_celery() -> Celery:
    if _celery is None:
        raise RuntimeError("Celery not initialized")
    return _celery


async def provide_session() -> AsyncIterator[AsyncSession]:
    async for s in get_session():
        yield s


SettingsDep = Annotated[Settings, Depends(provide_settings)]
PipelineDep = Annotated[RagPipeline, Depends(provide_pipeline)]
CeleryDep = Annotated[Celery, Depends(provide_celery)]
SessionDep = Annotated[AsyncSession, Depends(provide_session)]
