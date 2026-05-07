"""Async SQLAlchemy engine + session factory.

One engine per process; sessions yielded per request via the `get_session` dependency.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from rag_core import Settings

_engine = None
_session_maker: async_sessionmaker[AsyncSession] | None = None


def init_db(settings: Settings) -> None:
    global _engine, _session_maker
    _engine = create_async_engine(settings.postgres_url, pool_pre_ping=True, future=True)
    _session_maker = async_sessionmaker(_engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    if _session_maker is None:
        raise RuntimeError("DB not initialized — call init_db() in app lifespan")
    async with _session_maker() as session:
        yield session


async def dispose_db() -> None:
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None
