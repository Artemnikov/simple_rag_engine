"""BGE-reranker-v2-m3 cross-encoder reranker.

Scores (query, passage) pairs in batches. Used to refine top-N from hybrid retrieval
down to the final top-k passed to the generator.
"""
from __future__ import annotations

from threading import Lock
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from FlagEmbedding import FlagReranker

from .config import Settings
from .logging import get_logger

log = get_logger(__name__)


class Reranker:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._model: FlagReranker | None = None
        self._lock = Lock()

    def _ensure_loaded(self) -> FlagReranker:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is None:
                from FlagEmbedding import FlagReranker
                log.info(
                    "loading_reranker",
                    model=self._settings.reranker_model,
                    device=self._settings.device,
                )
                self._model = FlagReranker(
                    self._settings.reranker_model,
                    use_fp16=self._settings.device.startswith("cuda"),
                    devices=self._settings.device,
                    cache_dir=str(self._settings.model_cache_dir),
                )
        return self._model

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        model = self._ensure_loaded()
        pairs = [[query, p] for p in passages]
        scores = model.compute_score(pairs, normalize=True)
        if isinstance(scores, float):
            return [scores]
        return [float(s) for s in scores]
