"""Parsers convert source artifacts (files, URLs, audio) into a `ParseResult`.

A `ParseResult` carries a Docling `DoclingDocument` (so the chunker has structure
it can rely on) plus stable metadata that downstream components need.
"""
from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Any

from ..types import SourceType

if TYPE_CHECKING:
    from docling.document_converter import DocumentConverter


@dataclass
class ParseResult:
    docling_doc: Any                     # docling_core.types.doc.DoclingDocument
    title: str
    source_type: SourceType
    lang: str | None = None              # parser-detected hint; chunker may refine per-chunk
    extra: dict[str, str | int | float | None] = field(default_factory=dict)


_converter: "DocumentConverter | None" = None
_converter_lock = Lock()


def get_document_converter() -> DocumentConverter:
    """Module-level Docling DocumentConverter cache (thread-safe)."""
    global _converter
    if _converter is not None:
        return _converter
    with _converter_lock:
        if _converter is None:
            from docling.document_converter import DocumentConverter
            _converter = DocumentConverter()
    return _converter


def markdown_to_parse_result(
    markdown: str,
    *,
    title: str,
    source_type: SourceType,
    lang: str | None = None,
    extra: dict[str, str | int | float | None] | None = None,
) -> ParseResult:
    """Convert a markdown string into a ParseResult via Docling (so chunker sees structure)."""
    converter = get_document_converter()
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", delete=False, encoding="utf-8"
    ) as f:
        f.write(markdown)
        tmp = Path(f.name)
    try:
        result = converter.convert(str(tmp))
        return ParseResult(
            docling_doc=result.document,
            title=title,
            source_type=source_type,
            lang=lang,
            extra=extra or {},
        )
    finally:
        tmp.unlink(missing_ok=True)
