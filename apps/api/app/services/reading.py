from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFound
from app.models import BookRating, ReadingGoal, ReadingProgress, User, UserBook
from app.services import recommendations as rec_svc
from app.services.catalog import get_book
from app.services.notifications import notify


def get_entry(db: Session, user_id: uuid.UUID, book_id: uuid.UUID) -> UserBook:
    ub = db.scalar(select(UserBook).where(UserBook.user_id == user_id, UserBook.book_id == book_id))
    if not ub:
        raise NotFound("This book is not in your library")
    return ub


def add(db: Session, user: User, book_id: uuid.UUID, status: str, source: str = "manual") -> UserBook:
    book = get_book(db, book_id)
    ub = db.scalar(select(UserBook).where(UserBook.user_id == user.id, UserBook.book_id == book.id))
    if ub:
        raise AppError("This book is already in your library", code="already_in_library", status_code=409)
    ub = UserBook(user_id=user.id, book_id=book.id, status=status, source=source)
    _apply_status_dates(ub, status)
    db.add(ub)
    db.flush()
    rec_svc.invalidate()
    return ub


def _apply_status_dates(ub: UserBook, status: str) -> None:
    today = date.today()
    if status == "reading" and not ub.started_at:
        ub.started_at = today
    if status == "completed":
        ub.started_at = ub.started_at or today
        ub.finished_at = ub.finished_at or today
        ub.progress_percent = 100.0
        if ub.book and ub.book.page_count:
            ub.current_page = ub.book.page_count


def update(db: Session, user: User, book_id: uuid.UUID, data: dict) -> UserBook:
    ub = get_entry(db, user.id, book_id)
    rating = data.pop("rating", None)
    status_before = ub.status
    for k, v in data.items():
        setattr(ub, k, v)
    if ub.started_at and ub.finished_at and ub.finished_at < ub.started_at:
        raise AppError("Finish date cannot be before start date", code="invalid_dates", status_code=422)
    if "status" in data and data["status"] != status_before:
        _apply_status_dates(ub, ub.status)
        if ub.status == "completed":
            _check_goal(db, user)
    if "current_page" in data or "progress_percent" in data:
        _log_progress(db, ub, data.get("current_page"), data.get("progress_percent"), None)
    if rating:
        set_rating(db, user.id, book_id, rating)
    rec_svc.invalidate()
    return ub


def _log_progress(db: Session, ub: UserBook, page: int | None, percent: float | None, note: str | None) -> None:
    last = db.scalar(select(ReadingProgress).where(ReadingProgress.user_book_id == ub.id)
                     .order_by(ReadingProgress.logged_at.desc()).limit(1))
    prev_page = (last.page if last and last.page is not None else 0)
    pages = page if page is not None else ub.current_page
    if percent is None and pages is not None and ub.book.page_count:
        percent = min(100.0, round(100 * pages / ub.book.page_count, 1))
        ub.progress_percent = percent
    db.add(ReadingProgress(user_book_id=ub.id, user_id=ub.user_id, page=pages, percent=percent,
                           pages_read=max(0, (pages or 0) - prev_page), note=note))


def log_progress(db: Session, user: User, book_id: uuid.UUID, page: int | None, percent: float | None, note: str | None) -> UserBook:
    ub = get_entry(db, user.id, book_id)
    if page is not None:
        if ub.book.page_count and page > ub.book.page_count:
            raise AppError("Page is beyond the book's page count", code="invalid_page", status_code=422)
        ub.current_page = page
    if percent is not None:
        ub.progress_percent = percent
    if ub.status == "want_to_read":
        ub.status = "reading"
        _apply_status_dates(ub, "reading")
    _log_progress(db, ub, page, percent, note)
    if (ub.progress_percent or 0) >= 100 and ub.status != "completed":
        ub.status = "completed"
        _apply_status_dates(ub, "completed")
        _check_goal(db, user)
    return ub


def set_rating(db: Session, user_id: uuid.UUID, book_id: uuid.UUID, rating: int) -> None:
    get_book(db, book_id)
    r = db.get(BookRating, (user_id, book_id))
    if r:
        r.rating = rating
    else:
        db.add(BookRating(user_id=user_id, book_id=book_id, rating=rating))
    db.flush()


def set_goal(db: Session, user_id: uuid.UUID, year: int, month: int | None, target: int) -> ReadingGoal:
    g = db.scalar(select(ReadingGoal).where(ReadingGoal.user_id == user_id, ReadingGoal.year == year,
                                            ReadingGoal.month.is_(None) if month is None else ReadingGoal.month == month))
    if g:
        g.target_books = target
    else:
        g = ReadingGoal(user_id=user_id, year=year, month=month, target_books=target)
        db.add(g)
    db.flush()
    return g


def _check_goal(db: Session, user: User) -> None:
    year = date.today().year
    goal = db.scalar(select(ReadingGoal).where(ReadingGoal.user_id == user.id, ReadingGoal.year == year,
                                               ReadingGoal.month.is_(None)))
    if not goal:
        return
    db.flush()
    done = db.scalar(select(func.count()).select_from(UserBook).where(
        UserBook.user_id == user.id, UserBook.status == "completed", UserBook.finished_at >= date(year, 1, 1)))
    if done == goal.target_books:
        notify(db, user.id, "goal", "Reading goal reached! 🎉", f"You've completed {done} books this year — your {year} goal.",
               "/reading")
