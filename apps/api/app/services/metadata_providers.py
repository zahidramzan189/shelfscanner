"""External bibliographic metadata providers (Open Library, Google Books).

Both are optional and may be unreachable; every call has a timeout and
returns ``None`` on any failure so callers degrade gracefully. Results carry
provider attribution which is stored on the book record.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import httpx

from ai.ocr.isbn import isbn13_to_isbn10, normalize_isbn, to_isbn13
from app.core.config import get_settings

log = logging.getLogger(__name__)


@dataclass
class ProviderBook:
    title: str
    authors: list[str]
    subtitle: str | None = None
    description: str | None = None
    publisher: str | None = None
    published_date: str | None = None
    publication_year: int | None = None
    page_count: int | None = None
    language: str | None = None
    genres: list[str] = field(default_factory=list)
    isbn_10: str | None = None
    isbn_13: str | None = None
    cover_url: str | None = None
    average_rating: float | None = None
    ratings_count: int | None = None
    source: str = ""
    source_id: str | None = None
    attribution: str = ""


def _year(date: str | None) -> int | None:
    if date and date[:4].isdigit():
        return int(date[:4])
    import re
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", date or "")
    return int(m.group(1)) if m else None


def _client() -> httpx.Client:
    return httpx.Client(timeout=get_settings().metadata_timeout_seconds, follow_redirects=True,
                        headers={"User-Agent": "ShelfScanner/1.0 (book recognition app)"})


def open_library(isbn13: str) -> ProviderBook | None:
    try:
        with _client() as c:
            r = c.get("https://openlibrary.org/api/books", params={"bibkeys": f"ISBN:{isbn13}", "format": "json", "jscmd": "data"})
            r.raise_for_status()
            data = r.json().get(f"ISBN:{isbn13}")
    except Exception as exc:
        log.info("Open Library lookup failed for %s: %s", isbn13, type(exc).__name__)
        return None
    if not data:
        return None
    ids = data.get("identifiers", {})
    return ProviderBook(
        title=data.get("title", "").strip(), subtitle=data.get("subtitle"),
        authors=[a["name"] for a in data.get("authors", []) if a.get("name")],
        publisher=(data.get("publishers") or [{}])[0].get("name"),
        published_date=data.get("publish_date"), publication_year=_year(data.get("publish_date")),
        page_count=data.get("number_of_pages"),
        genres=[s["name"].title() for s in data.get("subjects", [])[:5] if s.get("name")],
        isbn_13=(ids.get("isbn_13") or [isbn13])[0], isbn_10=(ids.get("isbn_10") or [None])[0],
        cover_url=(data.get("cover") or {}).get("large"),
        source="openlibrary", source_id=data.get("key"), attribution="Metadata from Open Library (openlibrary.org)",
    )


def google_books(isbn13: str) -> ProviderBook | None:
    s = get_settings()
    params = {"q": f"isbn:{isbn13}"}
    if s.google_books_api_key:
        params["key"] = s.google_books_api_key
    try:
        with _client() as c:
            r = c.get("https://www.googleapis.com/books/v1/volumes", params=params)
            r.raise_for_status()
            items = r.json().get("items") or []
    except Exception as exc:
        log.info("Google Books lookup failed for %s: %s", isbn13, type(exc).__name__)
        return None
    if not items:
        return None
    v = items[0].get("volumeInfo", {})
    ids = {i["type"]: i["identifier"] for i in v.get("industryIdentifiers", [])}
    return ProviderBook(
        title=v.get("title", "").strip(), subtitle=v.get("subtitle"), authors=v.get("authors", []),
        description=v.get("description"), publisher=v.get("publisher"), published_date=v.get("publishedDate"),
        publication_year=_year(v.get("publishedDate")), page_count=v.get("pageCount"), language=v.get("language"),
        genres=v.get("categories", [])[:5], isbn_13=ids.get("ISBN_13", isbn13), isbn_10=ids.get("ISBN_10"),
        cover_url=(v.get("imageLinks") or {}).get("thumbnail"), average_rating=v.get("averageRating"),
        ratings_count=v.get("ratingsCount"), source="googlebooks", source_id=items[0].get("id"),
        attribution="Metadata from Google Books",
    )


_PROVIDERS = {"openlibrary": open_library, "googlebooks": google_books}


def lookup_isbn(isbn: str) -> ProviderBook | None:
    isbn13 = to_isbn13(normalize_isbn(isbn))
    if not isbn13:
        return None
    for name in get_settings().metadata_providers:
        fn = _PROVIDERS.get(name)
        result = fn(isbn13) if fn else None
        if result and result.title:
            if not result.isbn_10:
                result.isbn_10 = isbn13_to_isbn10(isbn13)
            return result
    return None


def fetch_image(url: str, max_bytes: int = 5 * 1024 * 1024) -> bytes | None:
    if not url.startswith(("https://", "http://")):
        return None
    try:
        with _client() as c:
            r = c.get(url.replace("http://", "https://", 1))
            if r.status_code == 200 and len(r.content) <= max_bytes:
                return r.content
    except Exception:
        return None
    return None
