"""Recommendations and search."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import Page, current_user, pagination
from app.core.database import get_db
from app.core.errors import AppError
from app.models import Book, SearchHistory, User
from app.services import recommendations as rec_svc
from app.services import search as search_svc
from app.services.presenters import book_card

router = APIRouter(tags=["discovery"])


@router.get("/recommendations")
def recommendations(limit: int = Query(20, ge=1, le=50), refresh: bool = False, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    rows = rec_svc.get_cached(db, user.id, k=limit, refresh=refresh)
    algorithm = rows[0].algorithm if rows else "content"
    return {"algorithm": algorithm, "generated_at": rows[0].generated_at if rows else None,
            "items": [{"book": book_card(r.book), "score": round(r.score, 4), "reasons": r.reasons,
                       "components": r.components} for r in rows]}


@router.get("/recommendations/similar/{book_id}")
def similar(book_id: uuid.UUID, limit: int = Query(10, ge=1, le=30), db: Session = Depends(get_db)):
    recs = rec_svc.similar(db, book_id, k=limit)
    books = {b.id: b for b in db.scalars(select(Book).where(Book.id.in_([r.book_id for r in recs])))}
    return {"items": [{"book": book_card(books[r.book_id]), "score": round(r.score, 4), "reasons": r.reasons}
                      for r in recs if r.book_id in books]}


def _filters(genre, language, year_from, year_to, author_id) -> search_svc.Filters:
    if year_from is not None and year_to is not None and year_from > year_to:
        raise AppError("year_from must be <= year_to", code="invalid_filter", status_code=422)
    return search_svc.Filters(genre, language, year_from, year_to, author_id)


@router.get("/search")
def search(q: str = Query("", max_length=300), genre: str | None = None, language: str | None = None,
           year_from: int | None = None, year_to: int | None = None, author_id: uuid.UUID | None = None,
           sort: str = "relevance", page: Page = Depends(pagination), user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    if sort not in search_svc.SORTS:
        raise AppError("Invalid sort", code="invalid_sort", status_code=422)
    f = _filters(genre, language, year_from, year_to, author_id)
    books, total = search_svc.keyword(db, q, f, sort, page.offset, page.size)
    if page.page == 1:
        search_svc.record(db, user.id, q, "keyword", f, total)
    return {"mode": "keyword", "items": [book_card(b) for b in books], "total": total, "page": page.page, "size": page.size}


@router.get("/search/semantic")
def semantic(q: str = Query(..., min_length=2, max_length=300), genre: str | None = None, language: str | None = None,
             year_from: int | None = None, year_to: int | None = None, page: Page = Depends(pagination),
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    f = _filters(genre, language, year_from, year_to, None)
    rows, total = search_svc.semantic(db, q, f, page.offset, page.size, user_id=user.id)
    if page.page == 1:
        search_svc.record(db, user.id, q, "semantic", f, total)
    from ai.embeddings.text import get_text_embedder
    return {"mode": "semantic", "model": get_text_embedder().model_id,
            "items": [{**book_card(b), "similarity": round(s, 4)} for b, s in rows],
            "total": total, "page": page.page, "size": page.size}


@router.get("/search/suggestions")
def suggestions(q: str = Query("", max_length=100), db: Session = Depends(get_db)):
    return search_svc.suggestions(db, q)


@router.get("/search/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(SearchHistory).where(SearchHistory.user_id == user.id)
                      .order_by(SearchHistory.created_at.desc()).limit(30)).all()
    return [{"id": r.id, "query": r.query, "mode": r.mode, "filters": r.filters, "results_count": r.results_count,
             "created_at": r.created_at} for r in rows]


@router.delete("/search/history", status_code=204)
def clear_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
