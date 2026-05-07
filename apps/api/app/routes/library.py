"""Document library: list and delete."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, select

from ..celery_client import DELETE_DOCUMENT
from ..deps import CeleryDep, PipelineDep, SessionDep, SettingsDep
from ..models import Document
from ..schemas import DocumentOut
from ..storage import delete_original_dir

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
async def list_documents(session: SessionDep) -> list[Document]:
    result = await session.execute(select(Document).order_by(Document.created_at.desc()))
    return list(result.scalars().all())


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(document_id: UUID, session: SessionDep) -> Document:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    return doc


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    session: SessionDep,
    settings: SettingsDep,
    pipeline: PipelineDep,
    celery: CeleryDep,
) -> None:
    doc = await session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    # Best-effort synchronous cleanup so the user sees instant deletion in the UI.
    pipeline.delete_document(document_id)
    delete_original_dir(settings.data_dir, document_id)
    await session.execute(delete(Document).where(Document.id == document_id))
    await session.commit()
    # Async cleanup task in case the worker holds a longer-running deletion (idempotent).
    celery.send_task(DELETE_DOCUMENT, args=[str(document_id)])
