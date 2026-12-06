from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ai.embeddings.text import get_text_embedder
from ai.recommendations.engine import BookFeatures, ItemItemCF, UserProfile, content_based, hybrid, similar_books
from app.models import Book, BookRating, Recommendation, ScanHistory, UserBook, UserFavorite, UserPreferences
from app.services.audit import inference_log
from app.services.catalog import get_book

STATUS_WEIGHT = {"want_to_read": 1.5, "reading": 2.0, "completed": 3.0, "abandoned": -1.0}
CF_TTL_SECONDS = 600


def _features(db: Session) -> list[BookFeatures]:
    model = get_text_embedder().model_id
    return [BookFeatures(b.id, {a.name for a in b.authors}, {g.name for g in b.genres}, b.language,
                         b.text_embedding if b.text_model == model else None)
            for b in db.scalars(select(Book).where(Book.deleted_at.is_(None)))]


def interactions_for(db: Session, user_ids: list[uuid.UUID] | None = None) -> dict[uuid.UUID, dict[uuid.UUID, float]]:
    """Implicit-feedback matrix from library status, favourites, ratings and confirmed scans."""
    data: dict[uuid.UUID, dict[uuid.UUID, float]] = defaultdict(lambda: defaultdict(float))

    def where(model):
        return [model.user_id.in_(user_ids)] if user_ids else []

    for ub in db.scalars(select(UserBook).where(*where(UserBook))):
        data[ub.user_id][ub.book_id] += STATUS_WEIGHT.get(ub.status, 1.0)
    for f in db.scalars(select(UserFavorite).where(*where(UserFavorite))):
        data[f.user_id][f.book_id] += 3.0
    for r in db.scalars(select(BookRating).where(*where(BookRating))):
        data[r.user_id][r.book_id] += r.rating - 3
    for s in db.scalars(select(ScanHistory).where(ScanHistory.confirmed_book_id.is_not(None),
                                                  ScanHistory.deleted_at.is_(None), *where(ScanHistory))):
        data[s.user_id][s.confirmed_book_id] += 1.0
    return {u: dict(items) for u, items in data.items()}


class _CFCache:
    lock = threading.Lock()
    model: ItemItemCF | None = None
    built_at = 0.0

    @classmethod
    def get(cls, db: Session) -> ItemItemCF:
        with cls.lock:
            if cls.model is None or time.time() - cls.built_at > CF_TTL_SECONDS:
                cls.model = ItemItemCF().fit(interactions_for(db))
                cls.built_at = time.time()
            return cls.model

    @classmethod
    def invalidate(cls) -> None:
        with cls.lock:
            cls.model = None


def generate(db: Session, user_id: uuid.UUID, k: int = 20) -> list[Recommendation]:
    prefs = db.get(UserPreferences, user_id)
    inter = interactions_for(db, [user_id]).get(user_id, {})
    profile = UserProfile(interactions=inter,
                          preferred_genres=set(prefs.favorite_genres or []) if prefs else set(),
                          preferred_authors=set(prefs.favorite_authors or []) if prefs else set(),
                          preferred_languages=set(prefs.preferred_languages or []) if prefs else set())
    with inference_log(db, "recommendation", "hybrid-v1", user_id) as info:
        feats = _features(db)
        content = content_based(profile, feats, k=k * 2)
        cf = _CFCache.get(db)
        collab = cf.recommend(inter, k=k * 2) if cf.ready else []
        merged = hybrid(content, collab, cf.ready, k=k)
        algorithm = "hybrid" if cf.ready and collab else "content"
        if not merged:
            # True cold start (no preferences, no activity): most-saved books across all readers.
            merged = _popular(db, exclude=set(inter), k=k)
            algorithm = "popular"
        info.update(algorithm=algorithm, cf_ready=cf.ready, n=len(merged))
    db.execute(delete(Recommendation).where(Recommendation.user_id == user_id))
    rows = [Recommendation(user_id=user_id, book_id=r.book_id, rank=i + 1, score=r.score, algorithm=algorithm,
                           reasons=r.reasons, components=r.components) for i, r in enumerate(merged)]
    db.add_all(rows)
    db.flush()
    return rows


def _popular(db: Session, exclude: set, k: int):
    from ai.recommendations.engine import Recommendation as Rec
    counts: dict = defaultdict(float)
    for items in interactions_for(db).values():
        for book_id, w in items.items():
            if w > 0:
                counts[book_id] += 1
    ranked = [b for b in sorted(counts, key=lambda b: -counts[b]) if b not in exclude][:k]
    top = max((counts[b] for b in ranked), default=1)
    return [Rec(b, counts[b] / top, [f"Saved by {int(counts[b])} ShelfScanner readers"], {"popularity": counts[b]}) for b in ranked]


def get_cached(db: Session, user_id: uuid.UUID, k: int, max_age_minutes: int = 60, refresh: bool = False) -> list[Recommendation]:
    rows = db.scalars(select(Recommendation).where(Recommendation.user_id == user_id).order_by(Recommendation.rank)).all()
    fresh = rows and (datetime.now(timezone.utc) - _aware(rows[0].generated_at)).total_seconds() < max_age_minutes * 60
    if refresh or not fresh:
        rows = generate(db, user_id, k=max(k, 20))
    seen = set(interactions_for(db, [user_id]).get(user_id, {}))
    return [r for r in rows if r.book_id not in seen][:k]


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def similar(db: Session, book_id: uuid.UUID, k: int = 10):
    target = get_book(db, book_id)
    feats = _features(db)
    tf = next((f for f in feats if f.book_id == target.id), None)
    return similar_books(tf, feats, k=k) if tf else []


def invalidate() -> None:
    _CFCache.invalidate()
