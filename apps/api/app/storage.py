"""Filesystem layout for original uploads.

Per-document directory: {data_dir}/originals/{document_id}/{filename}
- One file per document for v1 (no multi-attachment yet).
- Filename preserved verbatim so users see what they uploaded.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from uuid import UUID


def originals_root(data_dir: Path) -> Path:
    return data_dir / "originals"


def document_dir(data_dir: Path, document_id: UUID) -> Path:
    return originals_root(data_dir) / str(document_id)


def save_upload(data_dir: Path, document_id: UUID, filename: str, content: bytes) -> Path:
    target_dir = document_dir(data_dir, document_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / filename
    target.write_bytes(content)
    return target


def find_original(data_dir: Path, document_id: UUID) -> Path | None:
    d = document_dir(data_dir, document_id)
    if not d.is_dir():
        return None
    for entry in d.iterdir():
        if entry.is_file():
            return entry
    return None


def delete_original_dir(data_dir: Path, document_id: UUID) -> None:
    d = document_dir(data_dir, document_id)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
