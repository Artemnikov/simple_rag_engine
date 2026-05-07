"""BGE-M3 embedder.

One model, three views: dense, sparse (lexical), multivec (ColBERT — currently unused).
We expose dense + sparse; multivec stays optional in case we add late-interaction rerank.

Lazy-loads the model on first call so worker/api startup stays fast.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from FlagEmbedding import BGEM3FlagModel

from .config import Settings
from .logging import get_logger

log = get_logger(__name__)


@dataclass
class SparseVec:
    """Qdrant-compatible sparse vector (sorted indices)."""
    indices: list[int]
    values: list[float]


@dataclass
class EmbeddedText:
    dense: list[float]
    sparse: SparseVec


class Embedder:
    """Thread-safe singleton wrapper around BGEM3FlagModel."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model: BGEM3FlagModel | None = None
        self._lock = Lock()

    def _ensure_loaded(self) -> BGEM3FlagModel:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is None:
                from FlagEmbedding import BGEM3FlagModel
                log.info(
                    "loading_embedder",
                    model=self._settings.embedding_model,
                    device=self._settings.device,
                )
                self._model = BGEM3FlagModel(
                    self._settings.embedding_model,
                    use_fp16=self._settings.device.startswith("cuda"),
                    devices=self._settings.device,
                    cache_dir=str(self._settings.model_cache_dir),
                )
        return self._model

    def encode_passages(self, texts: list[str]) -> list[EmbeddedText]:
        return self._encode(texts, is_query=False)

    def encode_queries(self, texts: list[str]) -> list[EmbeddedText]:
        return self._encode(texts, is_query=True)

    def encode_query(self, text: str) -> EmbeddedText:
        return self.encode_queries([text])[0]

    def _encode(self, texts: list[str], *, is_query: bool) -> list[EmbeddedText]:
        if not texts:
            return []
        model = self._ensure_loaded()
        fn = model.encode_queries if is_query else model.encode_corpus
        out = fn(
            texts,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
            batch_size=8 if is_query else 4,
            max_length=8192,
        )
        dense_arr = out["dense_vecs"]
        lex = out["lexical_weights"]
        results: list[EmbeddedText] = []
        for i, text in enumerate(texts):
            sparse = _to_sparse_vec(lex[i])
            results.append(
                EmbeddedText(dense=dense_arr[i].tolist(), sparse=sparse)
            )
        return results


def _to_sparse_vec(lex_weights: dict[str | int, float]) -> SparseVec:
    """Convert BGE-M3 lexical_weights dict into Qdrant SparseVec (sorted by index).

    BGE-M3 emits token-id keys as strings; Qdrant requires int indices, sorted ascending.
    Empty dict → empty vector (Qdrant tolerates this; treated as no overlap).
    """
    if not lex_weights:
        return SparseVec(indices=[], values=[])
    items = sorted(((int(k), float(v)) for k, v in lex_weights.items()), key=lambda x: x[0])
    return SparseVec(
        indices=[i for i, _ in items],
        values=[v for _, v in items],
    )
