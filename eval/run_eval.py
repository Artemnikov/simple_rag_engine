"""Run the golden eval set through the full pipeline and score with Ragas.

Usage:
    uv run --group eval python eval/run_eval.py [--limit N] [--out path]

Assumes:
- Qdrant + Postgres are up
- The relevant documents have been ingested (the script does NOT ingest)
- OPENAI_API_KEY is set (Ragas uses an LLM to score)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from rag_core import RagPipeline, get_settings, setup_logging


def load_golden(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip() and not line.lstrip().startswith("#")]


async def collect(pipeline: RagPipeline, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i, item in enumerate(items, start=1):
        q = item["question"]
        t0 = time.perf_counter()
        result = await pipeline.answer(q)
        dt = time.perf_counter() - t0
        rows.append({
            "question": q,
            "answer": result["answer"],
            "contexts": result["contexts"],
            "ground_truth": item.get("ideal_answer", ""),
            "must_cite_doc_ids": item.get("must_cite_doc_ids", []),
            "actual_doc_ids": [str(c.document_id) for c in result["citations"]],
            "latency_s": dt,
        })
        print(f"[{i}/{len(items)}] {dt:5.1f}s  {q[:80]}")
    return rows


def score_with_ragas(rows: list[dict[str, Any]]) -> dict[str, Any]:
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )

    ds = Dataset.from_list([
        {
            "question": r["question"],
            "answer": r["answer"],
            "contexts": r["contexts"],
            "ground_truth": r["ground_truth"],
        }
        for r in rows
    ])
    scores = evaluate(ds, metrics=[faithfulness, context_precision, context_recall, answer_relevancy])
    return {
        "summary": {k: float(v) for k, v in scores._repr_dict.items()} if hasattr(scores, "_repr_dict") else dict(scores),
        "rows": scores.to_pandas().to_dict(orient="records"),
    }


def citation_recall(rows: list[dict[str, Any]]) -> float:
    """Fraction of golden 'must_cite_doc_ids' that appear in actual citations.

    Independent of Ragas; lets us spot-check whether expected sources show up.
    """
    hits = total = 0
    for r in rows:
        must = set(r.get("must_cite_doc_ids") or [])
        if not must:
            continue
        actual = set(r.get("actual_doc_ids") or [])
        hits += len(must & actual)
        total += len(must)
    return hits / total if total else float("nan")


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden", default="eval/golden.jsonl")
    parser.add_argument("--out", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-ragas", action="store_true", help="Skip Ragas scoring")
    args = parser.parse_args()

    settings = get_settings()
    setup_logging(settings.log_level)
    pipeline = RagPipeline(settings)
    pipeline.bootstrap()

    items = load_golden(Path(args.golden))
    if args.limit:
        items = items[: args.limit]
    if not items:
        print("No golden items.")
        return

    rows = await collect(pipeline, items)

    out_path = Path(args.out or f"eval/runs/{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    payload: dict[str, Any] = {
        "rows": rows,
        "citation_recall": citation_recall(rows),
        "model": settings.openai_model,
        "embedding_model": settings.embedding_model,
        "reranker_model": settings.reranker_model if settings.rerank_enabled else None,
        "timestamp": datetime.now().isoformat(),
    }
    if not args.no_ragas:
        try:
            payload["ragas"] = score_with_ragas(rows)
        except Exception as e:
            payload["ragas_error"] = str(e)

    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"\nWrote {out_path}")
    if "ragas" in payload:
        print("Ragas:", json.dumps(payload["ragas"]["summary"], indent=2))
    print(f"citation_recall: {payload['citation_recall']:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
