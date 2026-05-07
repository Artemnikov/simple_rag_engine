"""Sparse vector conversion: BGE-M3 lexical_weights → Qdrant SparseVec."""
from __future__ import annotations

from rag_core.embedding import _to_sparse_vec


def test_string_token_ids_are_converted_to_int_and_sorted() -> None:
    weights = {"15": 0.5, "3": 0.2, "100": 0.9}
    sv = _to_sparse_vec(weights)
    assert sv.indices == [3, 15, 100]
    assert sv.values == [0.2, 0.5, 0.9]


def test_int_token_ids_supported() -> None:
    weights = {2: 0.4, 7: 0.1}
    sv = _to_sparse_vec(weights)
    assert sv.indices == [2, 7]
    assert sv.values == [0.4, 0.1]


def test_empty_returns_empty() -> None:
    sv = _to_sparse_vec({})
    assert sv.indices == []
    assert sv.values == []
