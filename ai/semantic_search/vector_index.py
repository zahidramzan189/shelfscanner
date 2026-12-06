"""In-process cosine-similarity index.

Used when the database does not have pgvector (e.g. local dev / SQLite tests)
and by evaluation scripts. With pgvector enabled the API pushes the same
query down to PostgreSQL (``<=>`` operator + HNSW index) instead.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Hit:
    key: object
    score: float


class VectorIndex:
    def __init__(self, dim: int) -> None:
        self.dim = dim
        self._keys: list[object] = []
        self._mat = np.zeros((0, dim), dtype=np.float32)

    def __len__(self) -> int:
        return len(self._keys)

    def build(self, keys: list[object], vectors: np.ndarray | list) -> "VectorIndex":
        mat = np.asarray(vectors, dtype=np.float32).reshape(-1, self.dim) if len(keys) else np.zeros((0, self.dim), np.float32)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1
        self._keys, self._mat = list(keys), mat / norms
        return self

    def search(self, query: np.ndarray, k: int = 10, exclude: set | None = None) -> list[Hit]:
        if not self._keys:
            return []
        q = np.asarray(query, dtype=np.float32)
        q = q / (np.linalg.norm(q) or 1)
        scores = self._mat @ q
        order = np.argsort(-scores)
        hits = []
        for i in order:
            key = self._keys[i]
            if exclude and key in exclude:
                continue
            hits.append(Hit(key=key, score=float(scores[i])))
            if len(hits) >= k:
                break
        return hits
