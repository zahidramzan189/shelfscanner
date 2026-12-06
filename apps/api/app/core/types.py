"""Portable column types."""
from __future__ import annotations

import numpy as np
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings


class Embedding(TypeDecorator):
    """Float vector column.

    * PostgreSQL + pgvector (USE_PGVECTOR=true): native ``vector(dim)`` with HNSW index and
      similarity search pushed down into SQL.
    * Otherwise: JSON array; similarity is computed in-process (ai.semantic_search.vector_index).
    """

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int, *args, **kwargs):
        self.dim = dim
        super().__init__(*args, **kwargs)

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and get_settings().use_pgvector:
            from pgvector.sqlalchemy import Vector
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        arr = np.asarray(value, dtype=np.float32)
        if arr.shape != (self.dim,):
            raise ValueError(f"Embedding must have shape ({self.dim},), got {arr.shape}")
        if dialect.name == "postgresql" and get_settings().use_pgvector:
            return arr
        return [round(float(x), 6) for x in arr]

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return np.asarray(value, dtype=np.float32)
