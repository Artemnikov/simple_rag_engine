# Runbook

## First-time setup

```bash
cp .env.example .env
# Edit .env — set OPENAI_API_KEY at minimum.
make install               # uv + pnpm
make up                    # qdrant + postgres + redis (infra only)
make migrate               # apply Alembic schema once
```

## Running the app (default: host venv, GPU on host)

Three terminals — api/worker need the GPU directly, web is just node:

```bash
# Terminal 1
make api          # uvicorn on :8000 with --reload

# Terminal 2
make worker       # celery worker, concurrency=1

# Terminal 3
make web          # next dev on :3000
```

Open http://localhost:3000.

This is the recommended setup: no NVIDIA Container Toolkit needed, fast reload,
native debugging, models cached in `data/models/` on the host.

## Fully containerised (optional)

Only needed if the host can't run the Python stack directly. Requires the
NVIDIA Container Toolkit:

```bash
make up-full           # builds + starts api, worker, web
make down-full
```

## Common operations

| Want to…                              | Do this |
|---------------------------------------|--------|
| Tail infra logs                       | `make logs` |
| Restart only postgres                 | `docker compose -f infra/docker-compose.yml --env-file .env restart postgres` |
| Reindex a doc                         | Delete it in Library, re-upload |
| Run unit tests                        | `make test` |
| Run eval                              | `make eval` |
| Wipe everything (destructive)         | `make down && docker volume rm document-rag_qdrant_data document-rag_postgres_data` |

## GPU sharing

The api and worker share one GPU. Default worker concurrency is 1 so we never
have two BGE-M3 forward passes contending. Bump it (`--concurrency=2`) if you
have headroom.

Peak VRAM (rough):
- api alone: ~3 GB (BGE-M3 + reranker, FP16)
- worker alone (audio job): ~6 GB (BGE-M3 + reranker + Whisper distil-large-v3)
- both at once: ~9 GB → fits 16 GB with headroom

## Failure modes

- **OpenAI rate limit / 5xx.** Generator retries 3× with exponential backoff
  (`tenacity`). On final failure the SSE stream emits `event: error`.
- **Crawl partial failure.** `crawl_and_index` continues past failed pages;
  successful pages are indexed; the job ends `completed`. Inspect logs for the
  list of skipped URLs.
- **Whisper OOM.** Drop to a smaller model (`WHISPER_MODEL=medium`) and restart
  the worker.
- **Qdrant collection mismatch.** If you change `dense_dim`, drop the collection
  in Qdrant; `RagPipeline.bootstrap()` will recreate it.

## Observability

Logs are JSON via `structlog`. Pipe through `jq` for readability:

```bash
make logs | jq -R 'fromjson? // .'
```

Health endpoint:
```bash
curl localhost:8000/health
```

## Backups

- Postgres: `docker compose -f infra/docker-compose.yml exec postgres pg_dump -U rag rag > rag.sql`
- Qdrant: snapshot via API: `curl -X POST localhost:6333/collections/chunks/snapshots`
- Originals: `tar -C data/originals -czf originals.tgz .`
