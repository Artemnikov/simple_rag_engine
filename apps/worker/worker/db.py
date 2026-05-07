"""Sync SQLAlchemy session for Celery tasks.

Workers use sync I/O — async would buy nothing here and complicates Celery's lifecycle.
We rewrite the asyncpg URL to psycopg2 if needed.
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from rag_core import Settings

_engine = None
_session_maker: sessionmaker[Session] | None = None


def init_db(settings: Settings) -> None:
    global _engine, _session_maker
    url = settings.postgres_url.replace("+asyncpg", "+psycopg2")
    if "+" not in url and url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    _engine = create_engine(url, pool_pre_ping=True, future=True)
    _session_maker = sessionmaker(_engine, expire_on_commit=False)


def get_session() -> Session:
    if _session_maker is None:
        raise RuntimeError("worker DB not initialized — call init_db() first")
    return _session_maker()
