"""Job status — single-shot GET and SSE stream of progress."""
from __future__ import annotations

import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sse_starlette.sse import EventSourceResponse

from ..deps import SessionDep
from ..models import IngestJob
from ..schemas import JobOut

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: UUID, session: SessionDep) -> IngestJob:
    job = await session.get(IngestJob, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    return job


@router.get("/{job_id}/stream")
async def stream_job(job_id: UUID, session: SessionDep) -> EventSourceResponse:
    """Server-Sent Events of a job's evolving state. Closes when terminal."""
    job = await session.get(IngestJob, job_id)
    if job is None:
        raise HTTPException(404, "job not found")

    async def event_stream():
        last_payload: str | None = None
        while True:
            await session.refresh(job)
            payload = json.dumps(JobOut.model_validate(job).model_dump(mode="json"))
            if payload != last_payload:
                yield {"event": "job", "data": payload}
                last_payload = payload
            if job.state in {"completed", "failed"}:
                yield {"event": "done", "data": payload}
                return
            await asyncio.sleep(1.0)

    return EventSourceResponse(event_stream())
