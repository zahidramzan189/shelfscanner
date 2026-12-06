from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import Page, client_ip, current_user, optional_user, pagination, require_permission
from app.core.database import get_db
from app.core.errors import AppError, Conflict, NotFound
from app.models import (Author, Book, BookAuthor, BookGenre, BookRating, BookReview, ContentReport, Genre, User,
                        UserBook, UserFavorite)
from app.schemas.common import BookIn, BookPatch, IsbnImportIn, RatingIn, ReportIn, ReviewIn
from app.services import catalog, reading
from app.services.audit import audit
from app.services.presenters import book_card, book_detail
from app.services.search import SORTS, Filters, keyword

router = APIRouter(tags=["books"])


@router.get("/books")
def list_books(q: str = "", genre: str | None = None, language: str | None = None,
               year_from: int | None = Query(None, ge=-3000, le=2100), year_to: int | None = Query(None, ge=-3000, le=2100),
               author_id: uuid.UUID | None = None, sort: str = "title", page: Page = Depends(pagination),
               db: Session = Depends(get_db)):
    if sort not in SORTS:
        raise AppError(f"sort must be one of {sorted(SORTS)}", code="invalid_sort", status_code=422)
    books, total = keyword(db, q, Filters(genre, language, year_from, year_to, author_id), sort, page.offset, page.size)
    return {"items": [book_card(b) for b in books], "total": total, "page": page.page, "size": page.size}


@router.get("/books/{book_id}")
def get_book(book_id: uuid.UUID, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    book = catalog.get_book(db, book_id)
    out = book_detail(book)
    stats = db.execute(select(func.avg(BookRating.rating), func.count()).where(BookRating.book_id == book.id)).one()
    out["community_rating"] = {"average": round(float(stats[0]), 2) if stats[0] else None, "count": stats[1]}
    if user:
        ub = db.scalar(select(UserBook).where(UserBook.user_id == user.id, UserBook.book_id == book.id))
        r = db.get(BookRating, (user.id, book.id))
        out["my"] = {"status": ub.status if ub else None, "current_page": ub.current_page if ub else None,
                     "progress_percent": ub.progress_percent if ub else None, "notes": ub.notes if ub else None,
                     "started_at": ub.started_at if ub else None, "finished_at": ub.finished_at if ub else None,
                     "rating": r.rating if r else None,
                     "favorite": db.get(UserFavorite, (user.id, book.id)) is not None}
    return out


@router.post("/books", status_code=201)
def create_book(data: BookIn, request: Request, user: User = Depends(require_permission("books:write")),
                db: Session = Depends(get_db)):
    book = catalog.upsert_book(db, **data.model_dump(), metadata_source="manual", created_by=user.id)
    audit(db, "book.create", actor_id=user.id, target_type="book", target_id=book.id, ip=client_ip(request))
    return book_detail(book)


@router.post("/books/import-isbn", status_code=201)
def import_isbn(data: IsbnImportIn, user: User = Depends(require_permission("books:write")), db: Session = Depends(get_db)):
    from ai.ocr.isbn import is_valid_isbn
    if not is_valid_isbn(data.isbn):
        raise AppError("Invalid ISBN checksum", code="invalid_isbn", status_code=422)
    book = catalog.import_by_isbn(db, data.isbn, created_by=user.id)
    if not book:
        raise NotFound("No metadata provider returned a record for this ISBN (or providers are unreachable)",
                       code="isbn_not_found")
    audit(db, "book.import_isbn", actor_id=user.id, target_type="book", target_id=book.id)
    return book_detail(book)


@router.patch("/books/{book_id}")
def update_book(book_id: uuid.UUID, data: BookPatch, request: Request,
                user: User = Depends(require_permission("books:write")), db: Session = Depends(get_db)):
    book = catalog.get_book(db, book_id)
    ed = book.primary_edition
    current = {"title": book.title, "subtitle": book.subtitle, "authors": [a.name for a in book.authors],
               "genres": [g.name for g in book.genres], "description": book.description, "language": book.language,
               "page_count": book.page_count, "publication_year": book.publication_year,
               "published_date": book.published_date, "publisher": book.publisher.name if book.publisher else None,
               "isbn_10": ed.isbn_10 if ed else None, "isbn_13": ed.isbn_13 if ed else None,
               "edition_name": ed.edition_name if ed else None}
    changes = data.model_dump(exclude_unset=True)
    merged = {**current, **changes}
    if catalog.find_duplicate(db, merged["title"], merged["authors"], exclude=book.id):
        raise Conflict("Another book with this title and author exists", code="duplicate_book")
    catalog.upsert_book(db, **merged, metadata_source=book.metadata_source, source_id=book.source_id,
                        attribution=book.attribution, average_rating=book.average_rating,
                        ratings_count=book.ratings_count, book=book)
    audit(db, "book.update", actor_id=user.id, target_type="book", target_id=book.id, ip=client_ip(request),
          details={"fields": sorted(changes)})
    return book_detail(book)


@router.delete("/books/{book_id}", status_code=204)
def delete_book(book_id: uuid.UUID, request: Request, user: User = Depends(require_permission("books:write")),
                db: Session = Depends(get_db)):
    book = catalog.get_book(db, book_id)
    book.deleted_at = datetime.now(timezone.utc)  # soft delete keeps users' history intact
    catalog.CatalogCache.invalidate()
    audit(db, "book.delete", actor_id=user.id, target_type="book", target_id=book.id, ip=client_ip(request))


@router.post("/books/{book_id}/cover")
async def upload_cover(book_id: uuid.UUID, file: UploadFile = File(...), user: User = Depends(require_permission("books:write")),
                       db: Session = Depends(get_db)):
    from app.core.config import get_settings
    book = catalog.get_book(db, book_id)
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    from ai.preprocessing.image_ops import ImageValidationError
    try:
        catalog.attach_cover(db, book, data, source="admin_upload")
    except ImageValidationError as exc:
        raise AppError(str(exc), code="invalid_image", status_code=422) from exc
    audit(db, "book.cover_upload", actor_id=user.id, target_type="book", target_id=book.id)
    return book_detail(book)


@router.put("/books/{book_id}/rating")
def rate(book_id: uuid.UUID, data: RatingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    reading.set_rating(db, user.id, book_id, data.rating)
    return {"rating": data.rating}


@router.get("/books/{book_id}/reviews")
def reviews(book_id: uuid.UUID, page: Page = Depends(pagination), db: Session = Depends(get_db)):
    catalog.get_book(db, book_id)
    q = select(BookReview).where(BookReview.book_id == book_id, BookReview.is_hidden.is_(False))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(BookReview.created_at.desc()).offset(page.offset).limit(page.size)).all()
    ids = [r.user_id for r in rows]
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))}
    ratings = dict(db.execute(select(BookRating.user_id, BookRating.rating)
                              .where(BookRating.book_id == book_id, BookRating.user_id.in_(ids))).all())
    return {"items": [{"id": r.id, "body": r.body, "created_at": r.created_at,
                       "author": users[r.user_id].username if r.user_id in users else "deleted",
                       "rating": ratings.get(r.user_id)} for r in rows], "total": total}


@router.post("/books/{book_id}/reviews", status_code=201)
def write_review(book_id: uuid.UUID, data: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    catalog.get_book(db, book_id)
    r = db.scalar(select(BookReview).where(BookReview.user_id == user.id, BookReview.book_id == book_id))
    if r:
        r.body = data.body
    else:
        r = BookReview(user_id=user.id, book_id=book_id, body=data.body)
        db.add(r)
    db.flush()
    return {"id": r.id, "body": r.body}


@router.post("/reviews/{review_id}/report", status_code=201)
def report_review(review_id: uuid.UUID, data: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(BookReview, review_id):
        raise NotFound("Review not found")
    db.add(ContentReport(reporter_id=user.id, target_type="review", target_id=str(review_id), reason=data.reason))
    return {"message": "Thanks — a moderator will review this."}


@router.get("/genres")
def genres(db: Session = Depends(get_db)):
    rows = db.execute(select(Genre.name, Genre.slug, func.count(BookGenre.book_id))
                      .join(BookGenre, BookGenre.genre_id == Genre.id)
                      .join(Book, Book.id == BookGenre.book_id).where(Book.deleted_at.is_(None))
                      .group_by(Genre.id).order_by(func.count(BookGenre.book_id).desc(), Genre.name)).all()
    return [{"name": n, "slug": s, "book_count": c} for n, s, c in rows]


@router.get("/authors")
def authors(q: str = "", page: Page = Depends(pagination), db: Session = Depends(get_db)):
    query = select(Author, func.count(BookAuthor.book_id)).join(BookAuthor).join(Book).where(Book.deleted_at.is_(None))
    if q:
        query = query.where(Author.normalized_name.ilike(f"%{catalog.normalize_name(q)}%"))
    query = query.group_by(Author.id).order_by(Author.name)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.offset(page.offset).limit(page.size)).all()
    return {"items": [{"id": a.id, "name": a.name, "book_count": c} for a, c in rows], "total": total}


@router.get("/authors/{author_id}")
def author(author_id: uuid.UUID, db: Session = Depends(get_db)):
    a = db.get(Author, author_id)
    if not a:
        raise NotFound("Author not found")
    books = db.scalars(select(Book).join(BookAuthor).where(BookAuthor.author_id == a.id, Book.deleted_at.is_(None))
                       .order_by(Book.publication_year.nulls_last())).all()
    genre_names = sorted({g.name for b in books for g in b.genres})
    return {"id": a.id, "name": a.name, "bio": a.bio, "genres": genre_names, "books": [book_card(b) for b in books]}
