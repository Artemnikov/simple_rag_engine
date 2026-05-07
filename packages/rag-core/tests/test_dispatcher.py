"""Dispatcher source-type detection by suffix."""
from __future__ import annotations

from pathlib import Path

from rag_core.parsers.dispatcher import detect_source_type
from rag_core.types import SourceType


def test_pdf() -> None:
    assert detect_source_type(Path("foo/bar.pdf")) is SourceType.PDF


def test_office() -> None:
    assert detect_source_type(Path("a.docx")) is SourceType.OFFICE
    assert detect_source_type(Path("a.pptx")) is SourceType.OFFICE
    assert detect_source_type(Path("a.xlsx")) is SourceType.OFFICE


def test_html_md() -> None:
    assert detect_source_type(Path("a.html")) is SourceType.HTML
    assert detect_source_type(Path("a.md")) is SourceType.HTML


def test_image() -> None:
    assert detect_source_type(Path("a.png")) is SourceType.IMAGE
    assert detect_source_type(Path("a.jpg")) is SourceType.IMAGE


def test_audio_video() -> None:
    assert detect_source_type(Path("clip.mp3")) is SourceType.AUDIO
    assert detect_source_type(Path("clip.mp4")) is SourceType.VIDEO


def test_unknown_falls_back_to_text() -> None:
    assert detect_source_type(Path("a.unknownext")) is SourceType.TEXT
