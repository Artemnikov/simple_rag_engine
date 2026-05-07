# Ingestion

Each upload or URL → one or more `Document` rows + one `IngestJob`. The API saves
the file, creates the rows, and enqueues a Celery task. The worker does the work.

## Parsers

| Source            | Parser                              | Notes |
|-------------------|-------------------------------------|-------|
| PDF (any)         | `Docling` `DocumentConverter`       | Layout, tables, OCR for scanned. |
| Office (docx etc.)| Docling                             | Native readers. |
| HTML / Markdown   | Docling                             | Native readers. |
| Image (png/jpg)   | Docling (OCR)                       | EasyOCR / TesseractOCR via Docling. |
| URL (single)      | `Crawl4AI` `AsyncWebCrawler`        | JS rendering; markdown extraction. |
| URL (recursive)   | Crawl4AI + `BFSDeepCrawlStrategy`   | Depth + same-domain + max_pages. |
| Audio / Video     | `faster-whisper` (distil-large-v3)  | VAD filtering; segmented transcripts. |

Crawl4AI and Whisper outputs are written as markdown to a temp file and re-parsed
through Docling, so every source produces a `DoclingDocument` and the chunker has
exactly one input shape.

## Chunking

`docling_core.transforms.chunker.hybrid_chunker.HybridChunker` with the BGE-M3
tokenizer. `max_tokens=512`, `merge_peers=True`. We `contextualize` chunks so the
heading path is included in the embedded text — this measurably improves retrieval.

Each `Chunk` row carries `page`, `section`, `lang`, `ord`, `token_count`. Lang is
parser-provided when available (Whisper auto-detects); otherwise `langdetect` is
called once per document.

## Embedding

`BGEM3FlagModel` (`BAAI/bge-m3`) in FP16 on CUDA. Single forward pass produces
both dense (1024d) and sparse (`lexical_weights`) representations. The sparse
dict's token-id keys (returned as strings) are converted to ints and sorted for
Qdrant's `SparseVector` format.

## Indexing

Qdrant collection `chunks`:
- named dense vector `dense` (1024d, cosine)
- named sparse vector `sparse` (no IDF modifier — BGE-M3 lexical weights are
  already learned)
- payload: `document_id`, `document_title`, `source_type`, `ord`, `text`, `page`,
  `section`, `lang`. Indexes on `document_id`, `lang`, `source_type`.

The Qdrant point id equals the Postgres `chunks.id`. Deletion can therefore filter
by `document_id` payload without joining anything.

## Recursive crawls

`POST /ingest/url` with `crawl_depth > 0` creates one root `Document`. The worker
runs the BFS crawl, then for each *additional* page (page #2 onwards) creates a
new `Document` row. Each page is independently retrievable; the root acts as a
visible entry in the Library.
