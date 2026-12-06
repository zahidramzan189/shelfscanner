"""ORM → API representation helpers (keeps response shapes consistent everywhere)."""
from __future__ import annotations

from app.core.config import get_settings
from app.models import Book, User, UserPreferences


def file_url(key: str | None) -> str | None:
    return f"{get_settings().api_prefix}/files/{key}" if key else None


def user_out(user: User, prefs: UserPreferences | None) -> dict:
    return {
        "id": user.id, "email": user.email, "username": user.username,
        "full_name": user.profile.full_name if user.profile else user.username,
        "bio": user.profile.bio if user.profile else None,
        "avatar_url": file_url(user.profile.avatar_key) if user.profile else None,
        "timezone": user.profile.timezone if user.profile else "UTC",
        "roles": user.role_names, "permissions": sorted(user.permission_codes),
        "email_verified": user.email_verified_at is not None,
        "onboarding_completed": bool(prefs and prefs.onboarding_completed),
        "created_at": user.created_at,
    }


def book_card(book: Book) -> dict:
    cover = book.cover
    ed = book.primary_edition
    return {
        "id": book.id, "title": book.title, "subtitle": book.subtitle,
        "authors": [{"id": a.id, "name": a.name} for a in book.authors],
        "genres": [g.name for g in book.genres],
        "publication_year": book.publication_year, "language": book.language,
        "isbn_13": ed.isbn_13 if ed else None,
        "cover_url": file_url(cover.storage_key) if cover else None,
        "thumbnail_url": file_url(cover.thumb_key or cover.storage_key) if cover else None,
    }


def book_detail(book: Book) -> dict:
    ed = book.primary_edition
    return {
        **book_card(book),
        "description": book.description, "page_count": book.page_count or (ed.page_count if ed else None),
        "published_date": book.published_date,
        "publisher": book.publisher.name if book.publisher else None,
        "isbn_10": ed.isbn_10 if ed else None,
        "average_rating": book.average_rating, "ratings_count": book.ratings_count,
        "metadata_source": book.metadata_source, "attribution": book.attribution,
        "editions": [{"id": e.id, "isbn_10": e.isbn_10, "isbn_13": e.isbn_13, "edition_name": e.edition_name,
                      "format": e.format, "published_date": e.published_date, "page_count": e.page_count}
                     for e in book.editions],
        "created_at": book.created_at, "updated_at": book.updated_at,
    }
