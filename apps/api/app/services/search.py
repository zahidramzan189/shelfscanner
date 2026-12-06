from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, and_, bindparam, case, func, or_, select
from sqlalchemy.orm import Session

from ai.embeddings.text import TEXT_DIM, get_text_embedder
from ai.ocr.isbn import normalize_isbn, to_isbn13
from app.core.config import get_settings
from app.core.types import Embedding
from app.models import Author, Book, BookAuthor, BookEdition, BookGenre, Genre, SearchHistory
from app.services.audit import inference_log
from app.services.catalog import CatalogCache, normalize_name

SORTS = {"relevance", "title", "year_desc", "year_asc", "newest"}


@dataclass
class Filters:
    genre: str | None = None        # genre slug
    language: str | None = None
    year_from: int | None = None
    year_to: int | None = None
    author_id: uuid.UUID | None = None

    def clauses(self) -> list:
        c = [Book.deleted_at.is_(None)]
        if self.genre:
            c.append(Book.id.in_(select(BookGenre.book_id).join(Genre).where(Genre.slug == self.genre)))
        if self.language:
            c.append(Book.language == self.language)
        if self.year_from is not None:
            c.append(Book.publication_year >= self.year_from)
        if self.year_to is not None:
            c.append(Book.publication_year <= self.year_to)
        if self.author_id:
            c.append(Book.id.in_(select(BookAuthor.book_id).where(BookAuthor.author_id == self.author_id)))
        return c

    def as_dict(self) -> dict:
        return {k: str(v) for k, v in self.__dict__.items() if v is not None}


def _is_pg(db: Session) -> bool:
    return db.get_bind().dialect.name == "postgresql"


def _tsvector():
    return func.to_tsvector("english", func.coalesce(Book.title, "") + " " + func.coalesce(Book.subtitle, "") + " " +
                            func.coalesce(Book.description, ""))


def keyword(db: Session, q: str, filters: Filters, sort: str, offset: int, limit: int) -> tuple[list[Book], int]:
    q = (q or "").strip()
    base: Select = select(Book).where(*filters.clauses())
    rank = None
    if q:
        isbn13 = to_isbn13(normalize_isbn(q)) if len(normalize_isbn(q)) in (10, 13) else None
        if isbn13:
            base = base.where(Book.id.in_(select(BookEdition.book_id).where(BookEdition.isbn_13 == isbn13)))
        else:
            like = f"%{normalize_name(q)}%"
            author_match = Book.id.in_(select(BookAuthor.book_id).join(Author).where(Author.normalized_name.ilike(like)))
            title_match = Book.normalized_title.ilike(like)
            conds = [title_match, author_match]
            if _is_pg(db):
                tsq = func.websearch_to_tsquery("english", q)
                conds.append(_tsvector().op("@@")(tsq))
                rank = (func.ts_rank(_tsvector(), tsq) + case((title_match, 1.0), else_=0.0) +
                        case((author_match, 0.8), else_=0.0))
            else:
                rank = case((title_match, 1.0), else_=0.0) + case((author_match, 0.8), else_=0.0)
            base = base.where(or_(*conds))
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    if sort == "title":
        base = base.order_by(Book.title)
    elif sort == "year_desc":
        base = base.order_by(Book.publication_year.desc().nulls_last(), Book.title)
    elif sort == "year_asc":
        base = base.order_by(Book.publication_year.asc().nulls_last(), Book.title)
    elif sort == "newest":
        base = base.order_by(Book.created_at.desc())
    else:
        base = base.order_by(rank.desc(), Book.title) if rank is not None else base.order_by(Book.title)
    return list(db.scalars(base.offset(offset).limit(limit)).unique()), total or 0


def semantic(db: Session, q: str, filters: Filters, offset: int, limit: int, user_id=None,
             min_score: float = 0.05) -> tuple[list[tuple[Book, float]], int]:
    emb = get_text_embedder()
    with inference_log(db, "semantic_search", emb.model_id, user_id) as info:
        qv = emb.embed_one(q)
        if _is_pg(db) and get_settings().use_pgvector:
            # Push the similarity search down to PostgreSQL (pgvector cosine distance, HNSW index).
            dist = Book.text_embedding.op("<=>")(bindparam("qv", qv, type_=Embedding(TEXT_DIM)))
            stmt = (select(Book, (1 - dist).label("score")).where(*filters.clauses(), Book.text_model == emb.model_id,
                                                                  (1 - dist) >= min_score).order_by(dist))
            total = db.scalar(select(func.count()).select_from(stmt.subquery()))
            rows = [(b, float(s)) for b, s in db.execute(stmt.offset(offset).limit(limit)).all()]
        else:
            hits = CatalogCache.snapshot(db).text_index.search(qv, k=1000)
            scores = {h.key: h.score for h in hits if h.score >= min_score}
            allowed = set(db.scalars(select(Book.id).where(and_(*filters.clauses()), Book.id.in_(list(scores)))))
            ranked = [k for k in sorted(scores, key=lambda k: -scores[k]) if k in allowed]
            total = len(ranked)
            page_ids = ranked[offset: offset + limit]
            books = {b.id: b for b in db.scalars(select(Book).where(Book.id.in_(page_ids)))}
            rows = [(books[i], scores[i]) for i in page_ids if i in books]
        info.update(results=total)
    return rows, total


def suggestions(db: Session, prefix: str, limit: int = 8) -> list[dict]:
    p = normalize_name(prefix)
    if len(p) < 2:
        return []
    titles = db.execute(select(Book.id, Book.title).where(Book.deleted_at.is_(None), Book.normalized_title.ilike(f"{p}%"))
                        .order_by(Book.title).limit(limit)).all()
    out = [{"type": "book", "id": str(i), "label": t} for i, t in titles]
    if len(out) < limit:
        authors = db.execute(select(Author.id, Author.name).where(or_(Author.normalized_name.ilike(f"{p}%"),
                                                                      Author.normalized_name.ilike(f"% {p}%")))
                             .order_by(Author.name).limit(limit - len(out))).all()
        out += [{"type": "author", "id": str(i), "label": n} for i, n in authors]
    if len(out) < limit:
        titles2 = db.execute(select(Book.id, Book.title).where(Book.deleted_at.is_(None), Book.normalized_title.ilike(f"% {p}%"))
                             .order_by(Book.title).limit(limit - len(out))).all()
        out += [{"type": "book", "id": str(i), "label": t} for i, t in titles2 if str(i) not in {o["id"] for o in out}]
    return out


def record(db: Session, user_id: uuid.UUID, q: str, mode: str, filters: Filters, n: int) -> None:
    if q.strip():
        db.add(SearchHistory(user_id=user_id, query=q.strip()[:300], mode=mode, filters=filters.as_dict(), results_count=n))
