"""Audio/video transcription via faster-whisper.

Produces a markdown transcript with `[mm:ss] heading` markers for each segment so
the chunker can carry timestamps as section metadata.
"""
from __future__ import annotations

from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

from ..config import Settings
from ..logging import get_logger
from ..types import SourceType
from . import ParseResult, markdown_to_parse_result

log = get_logger(__name__)


_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


_model: "WhisperModel | None" = None
_model_lock = Lock()


def _ensure_loaded(settings: Settings) -> WhisperModel:
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is None:
            from faster_whisper import WhisperModel
            log.info("loading_whisper", model=settings.whisper_model, device=settings.device)
            compute_type = "float16" if settings.device.startswith("cuda") else "int8"
            _model = WhisperModel(
                settings.whisper_model,
                device=settings.device.split(":")[0],
                compute_type=compute_type,
                download_root=str(settings.model_cache_dir),
            )
    return _model


def parse_audio(path: Path, settings: Settings, *, title: str | None = None) -> ParseResult:
    model = _ensure_loaded(settings)
    log.info("whisper_transcribe_start", path=str(path))
    segments, info = model.transcribe(
        str(path), beam_size=5, vad_filter=True, word_timestamps=False
    )
    md_lines: list[str] = [f"# {title or path.stem}", ""]
    for seg in segments:
        ts = _fmt_ts(seg.start)
        md_lines.append(f"## [{ts}]")
        md_lines.append(seg.text.strip())
        md_lines.append("")
    markdown = "\n".join(md_lines)
    log.info(
        "whisper_transcribe_done",
        path=str(path),
        lang=info.language,
        duration=info.duration,
    )
    src = SourceType.VIDEO if path.suffix.lower() in _VIDEO_SUFFIXES else SourceType.AUDIO
    return markdown_to_parse_result(
        markdown, title=title or path.stem, source_type=src, lang=info.language
    )


def _fmt_ts(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{m:d}:{s:02d}"
