# Retrieval & Generation

Two-stage retrieval, then an OpenAI completion that emits inline `[n]` citations
which the UI turns into clickable chips.

## Query rewriting (optional, default ON)

A short LLM call rephrases the user message into a self-contained search query in
the user's own language. Reduces the "conversational query → terse retrieval" gap
without expanding context. Falls back to the original message on any error.

## Stage 1 — hybrid retrieval

```python
client.query_points(
    "chunks",
    prefetch=[
        Prefetch(query=dense_q, using="dense", limit=50, filter=filters),
        Prefetch(query=sparse_q, using="sparse", limit=50, filter=filters),
    ],
    query=FusionQuery(fusion=Fusion.RRF),
    limit=50,
    with_payload=True,
)
```

- BGE-M3 produces both query vectors in one forward pass.
- RRF (Reciprocal Rank Fusion) is parameter-free, robust, and well-supported by
  Qdrant — chosen over weighted score blending which requires per-corpus tuning.
- The 50 candidates are intentionally generous to give the cross-encoder room.

## Stage 2 — rerank

`BGE-reranker-v2-m3` cross-encoder scores the 50 `(query, passage)` pairs.
`compute_score(..., normalize=True)` returns 0–1 scores; we sort and take top-8.

The cross-encoder catches semantic matches the bi-encoder misses, especially for
multi-hop queries and queries that hinge on a specific phrase. Disable with
`RERANK_ENABLED=false` to ablate.

## Generation

Context block:
```
[1] Title (Section · p.12)
chunk text…

[2] Other Title
chunk text…
```

System prompt enforces:
- cite every factual claim with `[n]`
- only use numbers that appear in the list
- if sources don't answer, say so
- match the user's language

Stream is forwarded over SSE to the UI:
- `token` — partial deltas
- `citations` — resolved `[n]` → chunk_id, document_id, snippet, page, section
- `done` — final envelope (full text + model + used_chunk_ids)

## Citation resolution

`_resolve_citations` (in `rag_core.generator`):
- finds `[n]` markers via regex
- ignores out-of-range / invalid numbers
- dedupes in first-mention order
- truncates snippets to ~240 chars at a word boundary

The UI's `AnswerWithCitations` walks the streamed text linearly, replacing each
valid `[n]` with a clickable chip. Partial markers (e.g. `[12` mid-stream) render
as plain text until the closing bracket arrives.
