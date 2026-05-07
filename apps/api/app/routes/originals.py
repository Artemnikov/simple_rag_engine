"""Serve the original uploaded file for a document.

Used by the UI's citation drawer to open the source side-by-side with the answer.
"""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..deps import SettingsDep
from ..storage import find_original

router = APIRouter(prefix="/originals", tags=["originals"])


@router.get("/{document_id}/file")
async def get_original(document_id: UUID, settings: SettingsDep) -> FileResponse:
    """Serve the original inline so the browser previews PDFs/images/etc.

    Passing `filename=` would force `Content-Disposition: attachment` (download).
    We send `inline` so PDFs render in the browser's built-in viewer.
    """
    path = find_original(settings.data_dir, document_id)
    if path is None:
        raise HTTPException(404, "original not found")
    return FileResponse(
        path,
        headers={"Content-Disposition": f'inline; filename="{path.name}"'},
    )
