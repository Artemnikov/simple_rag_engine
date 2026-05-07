"""Source formatting for the LLM context block.

Verifies numbering is 1-based and section/page metadata is included.
"""
from __future__ import annotations

from uuid import uuid4

from rag_core.generator import _format_sources
from rag_core.types import Chunk, RetrievedChunk


def _r(text: str, title: str, *, section: str | None = None, page: int | None = None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk=Chunk(id=uuid4(), document_id=uuid4(), ord=0, text=text, section=section, page=page),
        score=1.0,
        document_title=title,
    )


def test_numbering_is_one_based() -> None:
    out = _format_sources([_r("a", "A"), _r("b", "B")])
    assert out.startswith("[1] A")
    assert "[2] B" in out


def test_includes_section_and_page() -> None:
    out = _format_sources([_r("x", "Doc", section="Methods > Setup", page=12)])
    assert "(Methods > Setup · p.12)" in out


def test_omits_location_when_absent() -> None:
    out = _format_sources([_r("y", "NoLoc")])
    assert "[1] NoLoc\ny" in out
