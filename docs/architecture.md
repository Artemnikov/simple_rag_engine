# Architecture

Single-user, local document RAG. OpenAI for generation; everything else local.

## Components

| Service     | Container       | Role |
|-------------|-----------------|------|
| `web`       | Node 20         | Next.js UI: Sources, Library, Chat, Settings |
| `api`       | CUDA 12.4       | FastAPI: ingest endpoints, chat SSE, library, jobs SSE, originals |
| `worker`    | CUDA 12.4       | Celery: parse → chunk → embed → upsert |
| `qdrant`    | qdrant 1.12     | Vector store (named `dense` + `sparse` per chunk) |
| `postgres`  | postgres 16     | Documents, chunks, jobs, chats, messages |
| `redis`     | redis 7         | Celery broker + result backend |

Both `api` and `worker` load BGE-M3 + reranker on GPU. Worker additionally loads
distil-large-v3 (Whisper) when audio/video is ingested.

## Data flow

### Ingest

```
upload ──┐
URL  ────┤── API creates Document + IngestJob rows ──> Celery queue
audio ───┘                                                 │
                                                           ▼
                                       worker.parse_and_index / crawl_and_index
                                                           │
                                                           ▼
                                Docling / Crawl4AI / Whisper  (parsing)
                                                           │
                                              HybridChunker (BGE-M3 tokenizer)
                                                           │
                                          BGE-M3 (dense + sparse, FP16, GPU)
                                                           │
                                          Qdrant upsert + Postgres chunks
                                                           │
                                                Job state → "completed"
```

### Query

```
user ──> POST /chat (SSE)
            │
            ▼
   Generator.rewrite_query (optional, cheap LLM call) ──> rewritten query
            │
            ▼
       BGE-M3 query embed (dense + sparse)
            │
            ▼
   Qdrant query_points + RRF fusion (top-50)
            │
            ▼
   BGE-reranker-v2-m3 (top-50 → top-8)
            │
            ▼
   OpenAI chat.completions (stream=True)  ──>  SSE tokens to UI
            │
            ▼
   Resolve [n] markers → Citation list  ──>  SSE citations to UI
```

## Storage

- Originals: `data/originals/{document_id}/<filename>` on a host bind-mount.
- Model cache: `data/models/` (HF + faster-whisper) bind-mounted into both api and worker containers, so models are downloaded once.
- Postgres: `documents`, `chunks`, `ingest_jobs`, `chats`, `messages`. Vectors live in Qdrant only; `chunks.id` (UUID) is also the Qdrant point id.

## Why this stack

- **Docling** owns layout, tables, OCR for messy PDFs. We feed everything else
  (Crawl4AI markdown, Whisper transcripts) through it too, so chunking is uniform.
- **BGE-M3** gives dense + sparse from one model (one GPU forward pass), and is
  multilingual — covers EN/RU/HE without separate models.
- **Qdrant hybrid + RRF** is the standard sound default for retrieval quality and
  needs no separate BM25 service.
- **BGE-reranker-v2-m3** adds the precision boost that single-stage retrieval
  can't reach, at a cost that fits 16 GB alongside BGE-M3.
- **OpenAI** is the generator because (a) the user has 16 GB VRAM and the heavy
  models already take it, (b) GPT-5 is a strong reasoner for multi-hop RAG.
