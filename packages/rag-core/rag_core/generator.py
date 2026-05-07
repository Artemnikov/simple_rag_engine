"""OpenAI generator: optional query rewriting + streaming answer with [n] citations.

Streams structured events to the caller:
- ("token", str)         partial text
- ("citations", list)    final resolved citations once stream ends
- ("done", RagAnswer)    full envelope (text accumulated, citations attached)

The caller (FastAPI SSE handler) forwards these to the UI.
"""
from __future__ import annotations

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

from openai import AsyncOpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import Settings
from .logging import get_logger
from .prompts import ANSWER_SYSTEM, ANSWER_USER_TEMPLATE, QUERY_REWRITE_SYSTEM
from .types import Citation, RagAnswer, RetrievedChunk

log = get_logger(__name__)


_CITATION_RE = re.compile(r"\[(\d+)\]")
_SNIPPET_LEN = 240


@dataclass
class GeneratorEvent:
    kind: str            # "token" | "citations" | "done" | "error"
    text: str | None = None
    citations: list[Citation] | None = None
    answer: RagAnswer | None = None
    error: str | None = None


class Generator:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        reraise=True,
    )
    async def rewrite_query(self, query: str) -> str:
        """Optional query rewriting for retrieval. Cheap call; falls back to original on error."""
        if not self._settings.query_rewriting_enabled:
            return query
        rw_extra: dict[str, object] = {}
        if self._settings.openai_base_url and self._settings.llm_num_ctx > 0:
            rw_extra["extra_body"] = {"options": {"num_ctx": self._settings.llm_num_ctx}}
        try:
            resp = await self._client.chat.completions.create(
                model=self._settings.openai_model,
                messages=[
                    {"role": "system", "content": QUERY_REWRITE_SYSTEM},
                    {"role": "user", "content": query},
                ],
                temperature=0,
                max_tokens=200,
                **rw_extra,  # type: ignore[arg-type]
            )
            rewritten = (resp.choices[0].message.content or "").strip()
            if rewritten and len(rewritten) < 4 * len(query) + 200:
                log.info("query_rewritten", original=query[:80], rewritten=rewritten[:80])
                return rewritten
            return query
        except Exception as e:
            log.warning("query_rewrite_failed", error=str(e))
            return query

    async def generate_stream(
        self, query: str, retrieved: list[RetrievedChunk]
    ) -> AsyncIterator[GeneratorEvent]:
        if not retrieved:
            answer = RagAnswer(
                text="No relevant sources found in the index for this question.",
                citations=[],
                used_chunk_ids=[],
                model=self._settings.openai_model,
            )
            yield GeneratorEvent(kind="done", answer=answer)
            return

        sources_block = _format_sources(retrieved)
        user_msg = ANSWER_USER_TEMPLATE.format(sources=sources_block, question=query)

        accumulated: list[str] = []
        extra: dict[str, object] = {}
        if self._settings.openai_base_url and self._settings.llm_num_ctx > 0:
            # Ollama honors {"options": {"num_ctx": N}} for OpenAI-compat calls.
            extra["extra_body"] = {"options": {"num_ctx": self._settings.llm_num_ctx}}
        try:
            stream = await self._client.chat.completions.create(
                model=self._settings.openai_model,
                messages=[
                    {"role": "system", "content": ANSWER_SYSTEM},
                    {"role": "user", "content": user_msg},
                ],
                temperature=0.1,
                stream=True,
                **extra,  # type: ignore[arg-type]
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    accumulated.append(delta)
                    yield GeneratorEvent(kind="token", text=delta)
        except Exception as e:
            log.error("generation_failed", error=str(e))
            yield GeneratorEvent(kind="error", error=str(e))
            return

        full_text = "".join(accumulated)
        citations = _resolve_citations(full_text, retrieved)
        used_chunk_ids = [c.chunk_id for c in citations]
        answer = RagAnswer(
            text=full_text,
            citations=citations,
            used_chunk_ids=used_chunk_ids,
            model=self._settings.openai_model,
        )
        yield GeneratorEvent(kind="citations", citations=citations)
        yield GeneratorEvent(kind="done", answer=answer)


def _format_sources(retrieved: list[RetrievedChunk]) -> str:
    """Render numbered passages for the LLM. Numbers are 1-based and stable per request."""
    lines: list[str] = []
    for i, r in enumerate(retrieved, start=1):
        loc_bits: list[str] = []
        if r.chunk.section:
            loc_bits.append(r.chunk.section)
        if r.chunk.page is not None:
            loc_bits.append(f"p.{r.chunk.page}")
        loc = f" ({' · '.join(loc_bits)})" if loc_bits else ""
        lines.append(f"[{i}] {r.document_title}{loc}\n{r.chunk.text}")
    return "\n\n".join(lines)


def _resolve_citations(
    answer_text: str, retrieved: list[RetrievedChunk]
) -> list[Citation]:
    """Map [n] markers in the answer back to retrieved chunks (deduped, in first-mention order)."""
    seen: dict[int, Citation] = {}
    for match in _CITATION_RE.finditer(answer_text):
        n = int(match.group(1))
        if n in seen or n < 1 or n > len(retrieved):
            continue
        r = retrieved[n - 1]
        snippet = r.chunk.text.strip().replace("\n", " ")
        if len(snippet) > _SNIPPET_LEN:
            snippet = snippet[:_SNIPPET_LEN].rsplit(" ", 1)[0] + "…"
        seen[n] = Citation(
            n=n,
            chunk_id=r.chunk.id,
            document_id=r.chunk.document_id,
            title=r.document_title,
            snippet=snippet,
            page=r.chunk.page,
            section=r.chunk.section,
        )
    return [seen[k] for k in sorted(seen)]
