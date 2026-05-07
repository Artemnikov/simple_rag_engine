"""File parser via Docling.

Handles PDF (native + scanned via OCR), Office (docx/pptx/xlsx), HTML, Markdown, images.
Docling owns layout recognition, table structure, OCR — we just call `convert`.
"""
from __future__ import annotations

from pathlib import Path

from ..logging import get_logger
from ..types import SourceType
from . import ParseResult, get_document_converter

log = get_logger(__name__)


_OFFICE_SUFFIXES = {".docx", ".pptx", ".xlsx"}
_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}
_HTML_SUFFIXES = {".html", ".htm"}
_MD_SUFFIXES = {".md", ".markdown"}


def parse_file(path: Path, *, title: str | None = None) -> ParseResult:
    log.info("docling_convert_start", path=str(path))
    converter = get_document_converter()
    result = converter.convert(str(path))
    if result.status.name not in {"SUCCESS", "PARTIAL_SUCCESS"}:
        raise RuntimeError(f"Docling conversion failed: {result.status} — {result.errors}")
    log.info("docling_convert_done", path=str(path), status=result.status.name)
    return ParseResult(
        docling_doc=result.document,
        title=title or path.stem,
        source_type=_source_type_for(path),
    )


def _source_type_for(path: Path) -> SourceType:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return SourceType.PDF
    if suffix in _OFFICE_SUFFIXES:
        return SourceType.OFFICE
    if suffix in _HTML_SUFFIXES or suffix in _MD_SUFFIXES:
        return SourceType.HTML
    if suffix in _IMAGE_SUFFIXES:
        return SourceType.IMAGE
    return SourceType.TEXT
