"""Source-type routing.

`parse(source)` picks the right parser by mime/suffix/scheme. Returns ParseResult(s).
"""
from __future__ import annotations

import mimetypes
from pathlib import Path, PurePath

from ..config import Settings
from ..types import SourceType
from . import ParseResult
from .crawl4ai_parser import CrawlConfig, parse_url_sync
from .docling_parser import parse_file
from .whisper_parser import parse_audio

_AUDIO_SUFFIXES = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac"}
_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def parse_local(path: Path, settings: Settings, *, title: str | None = None) -> ParseResult:
    """Parse a local file, dispatching by suffix."""
    suffix = path.suffix.lower()
    if suffix in _AUDIO_SUFFIXES or suffix in _VIDEO_SUFFIXES:
        return parse_audio(path, settings, title=title)
    return parse_file(path, title=title)


def parse_remote(url: str, *, crawl: CrawlConfig | None = None) -> list[ParseResult]:
    """Fetch one URL or run a recursive crawl."""
    return parse_url_sync(url, crawl)


def detect_source_type(path: PurePath) -> SourceType:
    """Best-effort source type from a path. Used for UI labels."""
    suffix = path.suffix.lower()
    if suffix in _AUDIO_SUFFIXES:
        return SourceType.AUDIO
    if suffix in _VIDEO_SUFFIXES:
        return SourceType.VIDEO
    if suffix == ".pdf":
        return SourceType.PDF
    if suffix in {".docx", ".pptx", ".xlsx"}:
        return SourceType.OFFICE
    if suffix in {".html", ".htm", ".md", ".markdown"}:
        return SourceType.HTML
    if suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
        return SourceType.IMAGE
    mime, _ = mimetypes.guess_type(path.name)
    if mime and mime.startswith("audio/"):
        return SourceType.AUDIO
    if mime and mime.startswith("video/"):
        return SourceType.VIDEO
    return SourceType.TEXT
