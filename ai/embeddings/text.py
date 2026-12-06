"""Text embedders for semantic search, RAG retrieval and content-based recommendations.

* ``SentenceTransformerEmbedder`` (preferred): all-MiniLM-L6-v2, 384-d, true
  semantic embeddings. Enabled with ``TEXT_EMBEDDER=minilm`` when
  ``sentence-transformers`` and the model weights are installed.
* ``LexicalHashEmbedder`` (baseline, always available): hashed word unigrams +
  bigrams + character 4-grams with a small hand-written concept-expansion
  table, projected into 384 dimensions. It captures lexical overlap and a
  limited set of genre/concept synonyms only. It is honest keyword-plus
  retrieval, not deep semantic understanding — documented as such.
"""
from __future__ import annotations

import logging
import os
import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

log = logging.getLogger(__name__)
TEXT_DIM = 384

_STOP = set("""a an the and or of to in on for with about by from as at is are was were be been this that these
those it its into over under than then so such not no but if what which who whom find me books book novel novels
some any show give want looking like""".split())

# Small, explicit concept-expansion table (no learned weights).
_CONCEPTS = {
    "ai": "artificial intelligence robot robots machine computer android sentient",
    "artificial": "ai robot machine computer",
    "robot": "ai android machine artificial",
    "consciousness": "mind identity self awareness sentience memory",
    "scifi": "science fiction space future technology",
    "sci-fi": "science fiction space future technology",
    "space": "planet galaxy stars interstellar astronaut",
    "dystopia": "dystopian totalitarian surveillance oppression future",
    "dystopian": "dystopia totalitarian surveillance oppression",
    "fantasy": "magic wizard dragon quest kingdom",
    "magic": "fantasy wizard spell sorcery",
    "romance": "love relationship courtship marriage",
    "love": "romance relationship",
    "mystery": "detective crime murder investigation",
    "detective": "mystery crime investigation",
    "war": "battle soldiers conflict military",
    "history": "historical past",
    "historical": "history past",
    "philosophy": "meaning existence ethics morality",
    "coming-of-age": "youth adolescence growing childhood",
    "family": "parents children siblings home",
}

_TOKEN = re.compile(r"[a-z0-9][a-z0-9\-']*")


def _expand(text: str) -> str:
    tokens = [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]
    extra = [_CONCEPTS[t] for t in tokens if t in _CONCEPTS]
    return " ".join(tokens + extra)


class TextEmbedder:
    name = "base"
    version = "0"
    dim = TEXT_DIM

    @property
    def model_id(self) -> str:
        return f"{self.name}@{self.version}"

    def embed(self, texts: list[str]) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


class LexicalHashEmbedder(TextEmbedder):
    name = "lexical-hash"
    version = "1.0"

    def __init__(self) -> None:
        self._words = HashingVectorizer(n_features=TEXT_DIM, ngram_range=(1, 2), alternate_sign=False,
                                        norm=None, preprocessor=_expand)
        self._chars = HashingVectorizer(n_features=TEXT_DIM, analyzer="char_wb", ngram_range=(4, 4),
                                        alternate_sign=False, norm=None, preprocessor=_expand)

    def embed(self, texts: list[str]) -> np.ndarray:
        w = self._words.transform(texts).toarray()
        c = self._chars.transform(texts).toarray()
        v = np.sqrt(w) + 0.3 * np.sqrt(c)  # sublinear term weighting
        norms = np.linalg.norm(v, axis=1, keepdims=True)
        norms[norms == 0] = 1
        return (v / norms).astype(np.float32)


class SentenceTransformerEmbedder(TextEmbedder):  # pragma: no cover - requires weights
    name = "all-MiniLM-L6-v2"
    version = "st"

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True).astype(np.float32)


@lru_cache(maxsize=1)
def get_text_embedder() -> TextEmbedder:
    if os.getenv("TEXT_EMBEDDER", "lexical-hash").lower() == "minilm":
        try:
            return SentenceTransformerEmbedder()
        except Exception as exc:
            log.warning("sentence-transformers unavailable (%s); using lexical baseline", exc)
    return LexicalHashEmbedder()


def book_document(title: str, authors: list[str], genres: list[str], description: str | None,
                  subtitle: str | None = None) -> str:
    """Canonical text representation of a book used for every text embedding."""
    parts = [title, subtitle or "", " ".join(authors), " ".join(genres), " ".join(genres), description or ""]
    return ". ".join(p for p in parts if p)
