from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Page, current_user, pagination
from app.core.database import get_db
from app.core.errors import AppError, Conflict, NotFound
from app.models import (Book, BookRating, CollectionBook, ReadingGoal, ReadingProgress, User, UserBook,
                        UserCollection, UserFavorite)
from app.schemas.common import (CollectionBookIn, CollectionIn, CollectionPatch, GoalIn, LibraryAdd, LibraryPatch,
                                ProgressIn)
from app.services import reading
from app.services import recommendations as rec_svc
from app.services.catalog import get_book
from app.services.presenters import book_card

router = APIRouter(tags=["library"])


def entry_out(db: Session, ub: UserBook) -> dict:
    r = db.get(BookRating, (ub.user_id, ub.book_id))
    return {"id": ub.id, "book": book_card(ub.book), "status": ub.status, "current_page": ub.current_page,
            "page_count": ub.book.page_count, "progress_percent": ub.progress_percent, "notes": ub.notes,
            "started_at": ub.started_at, "finished_at": ub.finished_at, "source": ub.source,
            "rating": r.rating if r else None, "added_at": ub.created_at, "updated_at": ub.updated_at,
            "favorite": db.get(UserFavorite, (ub.user_id, ub.book_id)) is not None}


@router.get("/library")
def list_library(status: str | None = Query(None, pattern="^(want_to_read|reading|completed|abandoned)$"),
                 q: str = "", sort: str = Query("recent", pattern="^(recent|title|progress)$"),
                 page: Page = Depends(pagination), user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(UserBook).join(Book).where(UserBook.user_id == user.id)
    if status:
        query = query.where(UserBook.status == status)
    if q.strip():
        query = query.where(Book.title.ilike(f"%{q.strip()}%"))
    order = {"recent": UserBook.updated_at.desc(), "title": Book.title,
             "progress": UserBook.progress_percent.desc().nulls_last()}[sort]
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(order).offset(page.offset).limit(page.size)).unique().all()
    counts = dict(db.execute(select(UserBook.status, func.count()).where(UserBook.user_id == user.id)
                             .group_by(UserBook.status)).all())
    return {"items": [entry_out(db, ub) for ub in rows], "total": total, "page": page.page, "size": page.size,
            "counts": counts}


@router.post("/library", status_code=201)
def add_to_library(data: LibraryAdd, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return entry_out(db, reading.add(db, user, data.book_id, data.status))


@router.patch("/library/{book_id}")
def update_entry(book_id: uuid.UUID, data: LibraryPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return entry_out(db, reading.update(db, user, book_id, data.model_dump(exclude_unset=True)))


@router.delete("/library/{book_id}", status_code=204)
def remove_entry(book_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(reading.get_entry(db, user.id, book_id))
    rec_svc.invalidate()


@router.post("/library/{book_id}/progress")
def progress(book_id: uuid.UUID, data: ProgressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.current_page is None and data.progress_percent is None:
        raise AppError("Provide current_page or progress_percent", code="invalid_progress", status_code=422)
    return entry_out(db, reading.log_progress(db, user, book_id, data.current_page, data.progress_percent, data.note))


@router.get("/library/{book_id}/progress")
def progress_history(book_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ub = reading.get_entry(db, user.id, book_id)
    rows = db.scalars(select(ReadingProgress).where(ReadingProgress.user_book_id == ub.id)
                      .order_by(ReadingProgress.logged_at.desc()).limit(100)).all()
    return [{"page": r.page, "percent": r.percent, "pages_read": r.pages_read, "note": r.note, "logged_at": r.logged_at}
            for r in rows]


# ---------------- favorites
@router.get("/favorites")
def favorites(page: Page = Depends(pagination), user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(UserFavorite).where(UserFavorite.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(UserFavorite.created_at.desc()).offset(page.offset).limit(page.size)).unique().all()
    return {"items": [{**book_card(f.book), "favorited_at": f.created_at} for f in rows], "total": total}


@router.put("/favorites/{book_id}", status_code=204)
def add_favorite(book_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_book(db, book_id)
    if not db.get(UserFavorite, (user.id, book_id)):
        db.add(UserFavorite(user_id=user.id, book_id=book_id))
    rec_svc.invalidate()


@router.delete("/favorites/{book_id}", status_code=204)
def remove_favorite(book_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    fav = db.get(UserFavorite, (user.id, book_id))
    if fav:
        db.delete(fav)
    rec_svc.invalidate()


# ---------------- collections
def _collection(db: Session, user: User, cid: uuid.UUID) -> UserCollection:
    c = db.get(UserCollection, cid)
    if not c or c.user_id != user.id:
        raise NotFound("Collection not found")
    return c


def collection_out(c: UserCollection, with_books: bool = False) -> dict:
    out = {"id": c.id, "name": c.name, "description": c.description, "is_public": c.is_public,
           "book_count": len(c.items), "created_at": c.created_at, "updated_at": c.updated_at,
           "preview": [book_card(i.book) for i in c.items[:4]]}
    if with_books:
        out["books"] = [{**book_card(i.book), "added_at": i.added_at} for i in c.items]
    return out


@router.get("/collections")
def list_collections(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserCollection).where(UserCollection.user_id == user.id).order_by(UserCollection.name)).all()
    return [collection_out(c) for c in rows]


@router.post("/collections", status_code=201)
def create_collection(data: CollectionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if db.scalar(select(UserCollection.id).where(UserCollection.user_id == user.id, UserCollection.name == data.name)):
        raise Conflict("You already have a collection with this name", code="duplicate_collection")
    c = UserCollection(user_id=user.id, **data.model_dump())
    db.add(c)
    db.flush()
    return collection_out(c)


@router.get("/collections/{cid}")
def get_collection(cid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return collection_out(_collection(db, user, cid), with_books=True)


@router.patch("/collections/{cid}")
def update_collection(cid: uuid.UUID, data: CollectionPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _collection(db, user, cid)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(c, k, v)
    return collection_out(c)


@router.delete("/collections/{cid}", status_code=204)
def delete_collection(cid: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_collection(db, user, cid))


@router.post("/collections/{cid}/books", status_code=201)
def add_to_collection(cid: uuid.UUID, data: CollectionBookIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _collection(db, user, cid)
    get_book(db, data.book_id)
    if not db.get(CollectionBook, (c.id, data.book_id)):
        c.items.append(CollectionBook(collection_id=c.id, book_id=data.book_id))
    db.flush()
    db.refresh(c)
    return collection_out(c, with_books=True)


@router.delete("/collections/{cid}/books/{book_id}", status_code=204)
def remove_from_collection(cid: uuid.UUID, book_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _collection(db, user, cid)
    item = db.get(CollectionBook, (c.id, book_id))
    if item:
        db.delete(item)


# ---------------- goals
@router.get("/reading/goals")
def goals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ReadingGoal).where(ReadingGoal.user_id == user.id)
                      .order_by(ReadingGoal.year.desc(), ReadingGoal.month.nulls_first())).all()
    return [{"id": g.id, "year": g.year, "month": g.month, "target_books": g.target_books} for g in rows]


@router.put("/reading/goals")
def set_goal(data: GoalIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    g = reading.set_goal(db, user.id, data.year, data.month, data.target_books)
    return {"id": g.id, "year": g.year, "month": g.month, "target_books": g.target_books}


@router.delete("/reading/goals/{goal_id}", status_code=204)
def delete_goal(goal_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    g = db.get(ReadingGoal, goal_id)
    if not g or g.user_id != user.id:
        raise NotFound("Goal not found")
    db.delete(g)
