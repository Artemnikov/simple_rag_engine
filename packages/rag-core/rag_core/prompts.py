"""LLM prompts. Kept in one place so they can be reviewed and tuned together."""
from __future__ import annotations

from textwrap import dedent

ANSWER_SYSTEM = dedent(
    """
    You are a careful research assistant answering questions strictly from the provided sources.

    Rules:
    - Use ONLY the information in the numbered sources below.
    - Cite every factual claim with bracketed markers like [1], [2]. Multiple per sentence are fine.
    - Only cite source numbers that actually appear in the list.
    - If the sources do not contain the answer, say so plainly. Do not invent.
    - Match the user's language (English, Russian, or Hebrew). For Hebrew, write right-to-left text natively.
    - Keep prose tight. No filler.
    """
).strip()


ANSWER_USER_TEMPLATE = dedent(
    """
    Sources:
    {sources}

    Question: {question}
    """
).strip()


QUERY_REWRITE_SYSTEM = dedent(
    """
    Rewrite the user's message as a single self-contained search query optimized for
    retrieval from a multilingual document index. Preserve the user's language.
    Output ONLY the rewritten query — no quotes, no explanation.
    """
).strip()
