"""Chat endpoint — streams the answer via SSE.

Events emitted:
- `token`     incremental text chunk (just the new delta)
- `citations` resolved [n] markers once generation completes
- `done`      final RagAnswer envelope
- `error`     surfaced backend failure
"""
from __future__ import annotations

import json

from fastapi import APIRouter
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from ..deps import PipelineDep, SessionDep
from ..models import Chat, Message
from ..schemas import ChatRequest

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("")
async def chat(payload: ChatRequest, pipeline: PipelineDep, session: SessionDep) -> EventSourceResponse:
    chat_row = await _ensure_chat(session, payload.chat_id)
    user_msg = Message(chat_id=chat_row.id, role="user", content=payload.message)
    session.add(user_msg)
    await session.commit()

    async def event_stream():
        # Send chat id once so the client can persist it.
        yield {"event": "chat", "data": json.dumps({"chat_id": str(chat_row.id)})}

        accumulated: list[str] = []
        citations_payload: list[dict] | None = None
        async for ev in pipeline.ask(payload.message):
            if ev.kind == "token" and ev.text is not None:
                accumulated.append(ev.text)
                yield {"event": "token", "data": json.dumps({"text": ev.text})}
            elif ev.kind == "citations" and ev.citations is not None:
                citations_payload = [c.model_dump(mode="json") for c in ev.citations]
                yield {"event": "citations", "data": json.dumps({"citations": citations_payload})}
            elif ev.kind == "done" and ev.answer is not None:
                # Persist assistant message with citations attached.
                final = Message(
                    chat_id=chat_row.id,
                    role="assistant",
                    content=ev.answer.text,
                    citations={"items": citations_payload or []},
                )
                session.add(final)
                await session.commit()
                yield {
                    "event": "done",
                    "data": json.dumps({
                        "text": ev.answer.text,
                        "model": ev.answer.model,
                        "used_chunk_ids": [str(x) for x in ev.answer.used_chunk_ids],
                    }),
                }
                return
            elif ev.kind == "error":
                yield {"event": "error", "data": json.dumps({"error": ev.error})}
                return

    return EventSourceResponse(event_stream())


async def _ensure_chat(session, chat_id):
    if chat_id is None:
        chat_row = Chat()
        session.add(chat_row)
        await session.flush()
        return chat_row
    chat_row = await session.get(Chat, chat_id)
    if chat_row is None:
        chat_row = Chat(id=chat_id)
        session.add(chat_row)
        await session.flush()
    return chat_row
