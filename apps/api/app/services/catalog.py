"""Book catalog: creation with duplicate detection, embeddings, cover processing, provider import,
plus the in-process catalog indexes used for recognition and semantic search."""
from __future__ import annotations

import re
import threading
import unicodedata
import uuid
from dataclasses import dataclass

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.computer_vision.local_features import LocalFeatures, extract as extract_local
from ai.embeddings.image import get_image_embedder
from ai.embeddings.text import book_document, get_text_embedder
from ai.ocr.isbn import isbn10_to_isbn13, isbn13_to_isbn10, normalize_isbn, to_isbn13
from ai.preprocessing.image_ops import decode_and_validate, resize_max, thumbnail, to_jpeg_bytes
from ai.recognition.pipeline import preprocess
from ai.semantic_search.vector_index import VectorIndex
from app.core.config import get_settings
from app.core.errors import AppError, Conflict, NotFound
from app.models import Author, Book, BookAuthor, BookEdition, BookGenre, BookImage, Genre, Publisher
from app.services import metadata_providers as providers
from app.services.storage import get_storage, new_key, thumb_key_for


def normalize_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def slugify(s: str) -> str:
    return normalize_name(s).replace(" ", "-")[:80]


# ---------------------------------------------------------------- entity helpers

def get_or_create_author(db: Session, name: str) -> Author:
    key = normalize_name(name)
    a = db.scalar(select(Author).where(Author.normalized_name == key))
    if not a:
        a = Author(name=name.strip(), normalized_name=key)
        db.add(a)
        db.flush()
    return a


def get_or_create_genre(db: Session, name: str) -> Genre:
    slug = slugify(name)
    g = db.scalar(select(Genre).where(Genre.slug == slug))
    if not g:
        g = Genre(name=name.strip()[:80], slug=slug)
        db.add(g)
        db.flush()
    return g


def get_or_create_publisher(db: Session, name: str | None) -> Publisher | None:
    if not name:
        return None
    p = db.scalar(select(Publisher).where(func.lower(Publisher.name) == name.strip().lower()))
    if not p:
        p = Publisher(name=name.strip()[:200])
        db.add(p)
        db.flush()
    return p


def find_by_isbn(db: Session, isbn: str) -> Book | None:
    n = normalize_isbn(isbn)
    isbn13 = to_isbn13(n)
    if not isbn13:
        return None
    ed = db.scalar(select(BookEdition).join(Book).where(BookEdition.isbn_13 == isbn13, Book.deleted_at.is_(None)))
    return ed.book if ed else None


def find_duplicate(db: Session, title: str, authors: list[str], exclude: uuid.UUID | None = None) -> Book | None:
    """Same normalised title + at least one shared normalised author ⇒ duplicate work."""
    q = select(Book).where(Book.normalized_title == normalize_name(title), Book.deleted_at.is_(None))
    if exclude:
        q = q.where(Book.id != exclude)
    wanted = {normalize_name(a) for a in authors}
    for b in db.scalars(q):
        if wanted & {a.normalized_name for a in b.authors}:
            return b
    return None


def _validated_isbns(isbn_10: str | None, isbn_13: str | None) -> tuple[str | None, str | None]:
    i10 = normalize_isbn(isbn_10) if isbn_10 else None
    i13 = normalize_isbn(isbn_13) if isbn_13 else None
    if i10 and not isbn10_to_isbn13(i10):
        raise AppError("Invalid ISBN-10 checksum", code="invalid_isbn", status_code=422)
    if i13 and not to_isbn13(i13):
        raise AppError("Invalid ISBN-13 checksum", code="invalid_isbn", status_code=422)
    if i10 and not i13:
        i13 = isbn10_to_isbn13(i10)
    if i13 and not i10:
        i10 = isbn13_to_isbn10(i13)
    if i10 and i13 and isbn10_to_isbn13(i10) != i13:
        raise AppError("ISBN-10 and ISBN-13 refer to different books", code="invalid_isbn", status_code=422)
    return i10, i13


def refresh_text_embedding(book: Book) -> None:
    emb = get_text_embedder()
    doc = book_document(book.title, [a.name for a in book.authors], [g.name for g in book.genres], book.description, book.subtitle)
    book.text_embedding = emb.embed_one(doc)
    book.text_model = emb.model_id


def upsert_book(db: Session, *, title: str, authors: list[str], genres: list[str] | None = None, subtitle: str | None = None,
                description: str | None = None, language: str | None = "en", page_count: int | None = None,
                publication_year: int | None = None, published_date: str | None = None, publisher: str | None = None,
                isbn_10: str | None = None, isbn_13: str | None = None, edition_name: str | None = None,
                average_rating: float | None = None, ratings_count: int | None = None, metadata_source: str = "manual",
                source_id: str | None = None, attribution: str | None = None, created_by: uuid.UUID | None = None,
                book: Book | None = None, allow_merge: bool = False) -> Book:
    """Create a book (or update ``book``). Enforces ISBN validity and duplicate detection."""
    if not title.strip() or not authors:
        raise AppError("Title and at least one author are required", code="invalid_book", status_code=422)
    i10, i13 = _validated_isbns(isbn_10, isbn_13)
    if i13:
        owner = find_by_isbn(db, i13)
        if owner and (book is None or owner.id != book.id):
            if allow_merge:
                return owner
            raise Conflict("A book with this ISBN already exists", code="duplicate_isbn", details={"book_id": str(owner.id)})
    if book is None:
        dup = find_duplicate(db, title, authors)
        if dup:
            if allow_merge:
                if i13 and not any(e.isbn_13 == i13 for e in dup.editions):
                    dup.editions.append(BookEdition(isbn_10=i10, isbn_13=i13, edition_name=edition_name,
                                                    page_count=page_count, published_date=published_date))
                return dup
            raise Conflict("This book already exists in the catalog", code="duplicate_book", details={"book_id": str(dup.id)})
        book = Book(title=title.strip(), normalized_title=normalize_name(title), created_by_id=created_by)
        db.add(book)
    book.title, book.normalized_title = title.strip(), normalize_name(title)
    book.subtitle, book.description = subtitle, description
    book.language = (language or "en")[:12]
    book.page_count, book.publication_year, book.published_date = page_count, publication_year, published_date
    pub = get_or_create_publisher(db, publisher)
    book.publisher_id = pub.id if pub else None
    book.average_rating, book.ratings_count = average_rating, ratings_count
    book.metadata_source, book.source_id, book.attribution = metadata_source, source_id, attribution
    book.author_links = [BookAuthor(author=get_or_create_author(db, a), position=i) for i, a in enumerate(dict.fromkeys(authors))]
    book.genre_links = [BookGenre(genre=get_or_create_genre(db, g)) for g in dict.fromkeys(genres or [])]
    if i13 and not any(e.isbn_13 == i13 for e in book.editions):
        book.editions.append(BookEdition(isbn_10=i10, isbn_13=i13, edition_name=edition_name, page_count=page_count,
                                         published_date=published_date, publisher_id=book.publisher_id))
    db.flush()
    refresh_text_embedding(book)
    CatalogCache.invalidate()
    return book


def attach_cover(db: Session, book: Book, data: bytes, source: str = "upload") -> BookImage:
    """Validate, normalise and store a cover; compute image embedding + local features for recognition."""
    s = get_settings()
    decoded = decode_and_validate(data, max_bytes=s.max_upload_mb * 1024 * 1024)
    img = resize_max(decoded.bgr, 1200)
    storage = get_storage()
    key = new_key("covers", "jpg")
    storage.put(key, to_jpeg_bytes(img, 88), "image/jpeg")
    storage.put(thumb_key_for(key), thumbnail(img), "image/jpeg")
    embedder = get_image_embedder()
    processed, _, _ = preprocess(img)
    lf = extract_local(img)
    lf_key = None
    if lf is not None:
        lf_key = new_key("features", "npz")
        storage.put(lf_key, lf.to_npz_bytes())
    for old in book.images:
        if old.kind == "cover":
            old.is_primary = False
    image = BookImage(book_id=book.id, kind="cover", is_primary=True, storage_key=key, thumb_key=thumb_key_for(key),
                      width=img.shape[1], height=img.shape[0], source=source, image_embedding=embedder.embed(processed),
                      image_model=embedder.model_id, local_features_key=lf_key)
    db.add(image)
    book.images.append(image)
    db.flush()
    CatalogCache.invalidate()
    return image


def import_by_isbn(db: Session, isbn: str, created_by: uuid.UUID | None = None) -> Book | None:
    """Return the catalog book for an ISBN, importing it from metadata providers if needed."""
    existing = find_by_isbn(db, isbn)
    if existing:
        return existing
    pb = providers.lookup_isbn(isbn)
    if not pb or not pb.authors:
        return None
    book = upsert_book(db, title=pb.title, subtitle=pb.subtitle, authors=pb.authors, genres=pb.genres,
                       description=pb.description, language=pb.language or "en", page_count=pb.page_count,
                       publication_year=pb.publication_year, published_date=pb.published_date, publisher=pb.publisher,
                       isbn_10=pb.isbn_10, isbn_13=pb.isbn_13, average_rating=pb.average_rating,
                       ratings_count=pb.ratings_count, metadata_source=pb.source, source_id=pb.source_id,
                       attribution=pb.attribution, created_by=created_by, allow_merge=True)
    if pb.cover_url and not book.cover:
        data = providers.fetch_image(pb.cover_url)
        if data:
            try:
                attach_cover(db, book, data, source=pb.source)
            except Exception:
                pass  # a bad remote cover must not block the import
    return book


def get_book(db: Session, book_id: uuid.UUID) -> Book:
    b = db.get(Book, book_id)
    if not b or b.deleted_at:
        raise NotFound("Book not found")
    return b


# ---------------------------------------------------------------- in-process indexes

@dataclass
class _Snapshot:
    version: int
    image_index: VectorIndex
    text_index: VectorIndex
    entries: list[tuple[uuid.UUID, str, list[str]]]
    feature_keys: dict[uuid.UUID, str]


class CatalogCache:
    """Process-local cache of catalog vectors. Invalidated on every catalog write in this process and
    refreshed when the book count/update watermark in the DB changes (other workers' writes)."""
    _lock = threading.Lock()
    _version = 0
    _snap: _Snapshot | None = None
    _watermark: tuple | None = None
    _features: dict[str, LocalFeatures | None] = {}

    @classmethod
    def invalidate(cls) -> None:
        with cls._lock:
            cls._version += 1
            cls._snap = None

    @classmethod
    def snapshot(cls, db: Session) -> _Snapshot:
        wm = db.execute(select(func.count(Book.id), func.max(Book.updated_at)).where(Book.deleted_at.is_(None))).one()
        wm = (wm[0], str(wm[1]), db.scalar(select(func.count(BookImage.id))))
        with cls._lock:
            if cls._snap is not None and cls._watermark == wm:
                return cls._snap
        books = db.scalars(select(Book).where(Book.deleted_at.is_(None))).all()
        img_model = get_image_embedder().model_id
        txt_model = get_text_embedder().model_id
        img_keys, img_vecs, txt_keys, txt_vecs, entries, feats = [], [], [], [], [], {}
        for b in books:
            entries.append((b.id, b.title, [a.name for a in b.authors]))
            if b.text_embedding is not None and b.text_model == txt_model:
                txt_keys.append(b.id)
                txt_vecs.append(b.text_embedding)
            for im in b.images:
                if im.image_embedding is not None and im.image_model == img_model:
                    img_keys.append(b.id)
                    img_vecs.append(im.image_embedding)
                if im.local_features_key and im.is_primary and im.kind == "cover":
                    feats[b.id] = im.local_features_key
        snap = _Snapshot(cls._version,
                         VectorIndex(get_image_embedder().dim).build(img_keys, np.array(img_vecs) if img_vecs else []),
                         VectorIndex(get_text_embedder().dim).build(txt_keys, np.array(txt_vecs) if txt_vecs else []),
                         entries, feats)
        with cls._lock:
            cls._snap, cls._watermark = snap, wm
        return snap

    @classmethod
    def local_features(cls, key: str) -> LocalFeatures | None:
        if key not in cls._features:
            data = get_storage().get(key)
            cls._features[key] = LocalFeatures.from_npz_bytes(data) if data else None
            if len(cls._features) > 5000:
                cls._features.pop(next(iter(cls._features)))
        return cls._features[key]


class DbCatalogView:
    """Adapter from the database to the recognition pipeline's CatalogView protocol."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.snap = CatalogCache.snapshot(db)

    def isbn_lookup(self, isbn13: str):
        b = find_by_isbn(self.db, isbn13)
        if b:
            return b.id
        imported = import_by_isbn(self.db, isbn13)  # not in catalog yet → ask providers
        return imported.id if imported else None

    def visual_search(self, vector, k):
        best: dict = {}
        for h in self.snap.image_index.search(vector, k * 3):
            best[h.key] = max(best.get(h.key, -1), h.score)
            if len(best) >= k:
                break
        return list(best.items())

    def text_entries(self):
        return self.snap.entries

    def local_features(self, book_id):
        key = self.snap.feature_keys.get(book_id)
        return CatalogCache.local_features(key) if key else None

    def size(self) -> int:
        return len(self.snap.entries)
