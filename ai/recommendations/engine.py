"""Recommendation algorithms: content-based, item-item collaborative filtering, hybrid.

All functions are pure (no DB access). The API assembles the inputs.

Interaction strength (implicit feedback) conventions used by the API:
    scanned/added = 1, want_to_read = 1.5, reading = 2, favorite = 3, completed = 3,
    abandoned = -1, explicit rating r(1..5) adds (r - 3).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np


@dataclass
class BookFeatures:
    book_id: object
    authors: set[str]
    genres: set[str]
    language: str | None
    text_vector: np.ndarray | None


@dataclass
class Recommendation:
    book_id: object
    score: float
    reasons: list[str] = field(default_factory=list)
    components: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"book_id": str(self.book_id), "score": round(self.score, 4), "reasons": self.reasons,
                "components": {k: round(v, 4) for k, v in self.components.items()}}


@dataclass
class UserProfile:
    interactions: dict[object, float]               # book_id → strength (positive = liked)
    preferred_genres: set[str] = field(default_factory=set)
    preferred_authors: set[str] = field(default_factory=set)
    preferred_languages: set[str] = field(default_factory=set)


def _norm(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n else v


def similar_books(target: BookFeatures, catalog: list[BookFeatures], k: int = 10) -> list[Recommendation]:
    """Item-to-item content similarity: text embedding cosine + author/genre overlap."""
    out = []
    for b in catalog:
        if b.book_id == target.book_id:
            continue
        cos = float(_norm(target.text_vector) @ _norm(b.text_vector)) if target.text_vector is not None and b.text_vector is not None else 0.0
        g_union = target.genres | b.genres
        jac = len(target.genres & b.genres) / len(g_union) if g_union else 0.0
        same_author = bool(target.authors & b.authors)
        score = 0.55 * max(cos, 0) + 0.30 * jac + (0.15 if same_author else 0)
        reasons = []
        if same_author:
            reasons.append(f"Also by {', '.join(sorted(target.authors & b.authors))}")
        if target.genres & b.genres:
            reasons.append(f"Shares genres: {', '.join(sorted(target.genres & b.genres)[:3])}")
        if cos > 0.35:
            reasons.append("Similar themes in description")
        out.append(Recommendation(b.book_id, score, reasons, {"text": cos, "genre": jac, "author": float(same_author)}))
    return sorted(out, key=lambda r: -r.score)[:k]


def content_based(profile: UserProfile, catalog: list[BookFeatures], k: int = 20) -> list[Recommendation]:
    by_id = {b.book_id: b for b in catalog}
    liked = [(by_id[b], w) for b, w in profile.interactions.items() if w > 0 and b in by_id]
    vecs = [w * _norm(b.text_vector) for b, w in liked if b.text_vector is not None]
    centroid = _norm(np.sum(vecs, axis=0)) if vecs else None
    genre_weight: dict[str, float] = defaultdict(float)
    author_weight: dict[str, float] = defaultdict(float)
    for g in profile.preferred_genres:
        genre_weight[g.lower()] += 1.0
    for a in profile.preferred_authors:
        author_weight[a.lower()] += 1.0
    for b, w in liked:
        for g in b.genres:
            genre_weight[g.lower()] += 0.5 * w
        for a in b.authors:
            author_weight[a.lower()] += 0.5 * w
    gmax = max(genre_weight.values(), default=1) or 1
    amax = max(author_weight.values(), default=1) or 1

    seen = set(profile.interactions)
    recs = []
    for b in catalog:
        if b.book_id in seen:
            continue
        g_score = max((genre_weight.get(g.lower(), 0) for g in b.genres), default=0) / gmax
        a_score = max((author_weight.get(a.lower(), 0) for a in b.authors), default=0) / amax
        t_score = (float(centroid @ _norm(b.text_vector))
                   if centroid is not None and b.text_vector is not None and centroid.shape == b.text_vector.shape else 0.0)
        lang_ok = not profile.preferred_languages or (b.language or "").lower() in {l.lower() for l in profile.preferred_languages}
        score = (0.45 * max(t_score, 0) + 0.35 * g_score + 0.20 * a_score) * (1.0 if lang_ok else 0.6)
        if score <= 0:
            continue
        reasons = []
        top_genres = [g for g in b.genres if genre_weight.get(g.lower(), 0) > 0]
        if top_genres:
            reasons.append(f"Matches your interest in {', '.join(sorted(top_genres)[:2])}")
        fav_authors = [a for a in b.authors if author_weight.get(a.lower(), 0) > 0]
        if fav_authors:
            reasons.append(f"By an author you like: {', '.join(fav_authors[:2])}")
        if t_score > 0.3:
            reasons.append("Similar to books in your library")
        recs.append(Recommendation(b.book_id, score, reasons or ["Popular in your preferred categories"],
                                   {"content_text": t_score, "genre": g_score, "author": a_score}))
    return sorted(recs, key=lambda r: -r.score)[:k]


class ItemItemCF:
    """Item-based collaborative filtering on implicit feedback (cosine over user vectors)."""

    MIN_USERS = 3
    MIN_INTERACTIONS = 10

    def __init__(self) -> None:
        self.items: list[object] = []
        self.sim: np.ndarray | None = None
        self.n_users = 0
        self.n_interactions = 0

    def fit(self, interactions: dict[object, dict[object, float]]) -> "ItemItemCF":
        users = list(interactions)
        items = sorted({i for u in interactions.values() for i in u}, key=str)
        self.items, self.n_users = items, len(users)
        self.n_interactions = sum(len(u) for u in interactions.values())
        if not self.ready:
            self.sim = None
            return self
        idx = {it: j for j, it in enumerate(items)}
        m = np.zeros((len(users), len(items)), dtype=np.float32)
        for ui, u in enumerate(users):
            for it, w in interactions[u].items():
                m[ui, idx[it]] = max(w, 0)
        norms = np.linalg.norm(m, axis=0)
        norms[norms == 0] = 1
        mn = m / norms
        self.sim = mn.T @ mn
        np.fill_diagonal(self.sim, 0)
        return self

    @property
    def ready(self) -> bool:
        return self.n_users >= self.MIN_USERS and self.n_interactions >= self.MIN_INTERACTIONS

    def recommend(self, user_items: dict[object, float], k: int = 20) -> list[Recommendation]:
        if self.sim is None:
            return []
        idx = {it: j for j, it in enumerate(self.items)}
        known = [(idx[i], w) for i, w in user_items.items() if i in idx and w > 0]
        if not known:
            return []
        scores = np.zeros(len(self.items), dtype=np.float32)
        for j, w in known:
            scores += w * self.sim[j]
        denom = sum(w for _, w in known)
        scores /= denom
        recs = []
        for j in np.argsort(-scores):
            item = self.items[j]
            if item in user_items or scores[j] <= 0:
                continue
            recs.append(Recommendation(item, float(scores[j]), ["Readers with similar libraries enjoyed this"],
                                       {"collaborative": float(scores[j])}))
            if len(recs) >= k:
                break
        return recs


def hybrid(content: list[Recommendation], collaborative: list[Recommendation], cf_ready: bool,
           k: int = 20, cf_weight: float = 0.4) -> list[Recommendation]:
    """Weighted blend after per-list max normalisation; falls back to content-only for cold start."""
    if not cf_ready or not collaborative:
        return content[:k]

    def normalize(recs):
        top = max((r.score for r in recs), default=1) or 1
        return {r.book_id: (r.score / top, r) for r in recs}

    c, f = normalize(content), normalize(collaborative)
    merged = []
    for book_id in set(c) | set(f):
        cs, cr = c.get(book_id, (0.0, None))
        fs, fr = f.get(book_id, (0.0, None))
        reasons = (cr.reasons if cr else []) + (fr.reasons if fr else [])
        comps = {**(cr.components if cr else {}), **(fr.components if fr else {})}
        merged.append(Recommendation(book_id, (1 - cf_weight) * cs + cf_weight * fs, reasons, comps))
    return sorted(merged, key=lambda r: -r.score)[:k]
