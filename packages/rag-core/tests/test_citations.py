"""Citation parsing must:
- map valid [n] markers back to retrieved chunks
- ignore out-of-range markers
- dedupe by first appearance
- preserve mention order
"""
from __future__ import annotations

from uuid import uuid4

from rag_core.generator import _resolve_citations
from rag_core.types import Chunk, RetrievedChunk


def _retrieved(text: str, title: str, *, page: int | None = None) -> RetrievedChunk:
    chunk = Chunk(
        id=uuid4(),
        document_id=uuid4(),
        ord=0,
        text=text,
        page=page,
    )
    return RetrievedChunk(chunk=chunk, score=1.0, document_title=title)


def test_resolves_in_order_and_dedupes() -> None:
    retrieved = [
        _retrieved("alpha text", "Alpha"),
        _retrieved("beta text", "Beta"),
        _retrieved("gamma text", "Gamma"),
    ]
    answer = "First fact [1]. Second fact [2][3]. Third reuses [1]."
    cites = _resolve_citations(answer, retrieved)
    assert [c.n for c in cites] == [1, 2, 3]
    assert cites[0].title == "Alpha"
    assert cites[1].title == "Beta"
    assert cites[2].title == "Gamma"


def test_ignores_out_of_range_markers() -> None:
    retrieved = [_retrieved("only one", "Solo")]
    answer = "Refer [1] and bogus [5][9]."
    cites = _resolve_citations(answer, retrieved)
    assert [c.n for c in cites] == [1]


def test_no_citations_when_none_in_text() -> None:
    retrieved = [_retrieved("data", "Doc")]
    cites = _resolve_citations("Plain answer with no markers.", retrieved)
    assert cites == []


def test_snippet_truncates_long_text() -> None:
    long_text = "word " * 200
    retrieved = [_retrieved(long_text, "Long")]
    cites = _resolve_citations("see [1]", retrieved)
    assert cites[0].snippet.endswith("…")
    assert len(cites[0].snippet) <= 250
