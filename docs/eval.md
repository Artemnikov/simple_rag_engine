# Evaluation

Goal: detect regressions and validate quality changes against your real corpus.

## Workflow

1. Ingest representative documents.
2. Curate `eval/golden.jsonl` — one JSON object per line:
   ```json
   {
     "question": "What is X?",
     "ideal_answer": "X is …",
     "must_cite_doc_ids": ["<uuid>", "<uuid>"]
   }
   ```
   Mix English / Russian / Hebrew. ~30 questions is a reasonable starting set.
3. `make eval` — runs the full pipeline against the live index, scores with
   Ragas, writes `eval/runs/<timestamp>.json`.
4. Make a change, `make eval` again, compare with `make eval-diff A=… B=…`.

## Metrics

**Ragas** (LLM-judged, uses `OPENAI_MODEL`):
- `faithfulness` — do generated claims follow from the retrieved contexts?
- `context_precision` — are the retrieved contexts on-topic for the question?
- `context_recall` — does retrieval cover what the ideal answer needs?
- `answer_relevancy` — does the answer actually address the question?

**Citation recall** (ours, deterministic):
- For questions that list `must_cite_doc_ids`, the fraction of those documents
  that appear in the answer's citations. Decoupled from Ragas; cheap to compute.

## Targets (initial)

These are sanity baselines, not aspirational targets:
- faithfulness ≥ 0.85
- context_precision ≥ 0.7
- citation_recall ≥ 0.8 on questions with `must_cite_doc_ids`

## Adding a new question

1. Pick a fact you've verified is in your corpus.
2. Write the question naturally (don't rephrase it to match the doc's wording —
   that's what retrieval is supposed to handle).
3. Write a short ideal answer. Single fact or short paragraph; not an essay.
4. Add `must_cite_doc_ids` for the documents you expect to be cited.

## Tips

- `--limit 5` while iterating saves Ragas tokens.
- `--no-ragas` runs only the deterministic checks (latency + citation recall);
  fast and free.
