"""Compare two eval runs side-by-side to spot regressions/improvements.

Usage:
    uv run python eval/diff.py eval/runs/A.json eval/runs/B.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("a")
    parser.add_argument("b")
    args = parser.parse_args()

    a = json.loads(Path(args.a).read_text())
    b = json.loads(Path(args.b).read_text())

    print(f"A: {args.a}\nB: {args.b}\n")

    a_summary = (a.get("ragas") or {}).get("summary") or {}
    b_summary = (b.get("ragas") or {}).get("summary") or {}
    metrics = sorted(set(a_summary) | set(b_summary))
    if metrics:
        print(f"{'metric':<24} {'A':>8} {'B':>8} {'Δ':>8}")
        for m in metrics:
            av = a_summary.get(m)
            bv = b_summary.get(m)
            d = (bv - av) if (av is not None and bv is not None) else None
            print(f"{m:<24} {fmt(av):>8} {fmt(bv):>8} {fmt(d):>8}")

    print(f"\ncitation_recall  A={fmt(a.get('citation_recall'))}  B={fmt(b.get('citation_recall'))}")

    # Per-question deltas
    a_rows = {r["question"]: r for r in a.get("rows", [])}
    b_rows = {r["question"]: r for r in b.get("rows", [])}
    common = sorted(set(a_rows) & set(b_rows))
    if common:
        print("\nLatency:")
        for q in common:
            la = a_rows[q].get("latency_s", 0.0)
            lb = b_rows[q].get("latency_s", 0.0)
            print(f"  {q[:60]:<60}  {la:5.1f}s → {lb:5.1f}s ({lb - la:+.1f})")


def fmt(v: float | None) -> str:
    return "—" if v is None else f"{v:.3f}"


if __name__ == "__main__":
    main()
