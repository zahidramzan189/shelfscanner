from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ReadingStatus = Literal["want_to_read", "reading", "completed", "abandoned"]


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=120)
    bio: str | None = Field(None, max_length=1000)
    timezone: str | None = Field(None, max_length=64)


class PreferencesUpdate(BaseModel):
    favorite_genres: list[str] | None = Field(None, max_length=20)
    favorite_authors: list[str] | None = Field(None, max_length=20)
    reading_interests: list[str] | None = Field(None, max_length=20)
    preferred_languages: list[str] | None = Field(None, max_length=10)
    yearly_goal: int | None = Field(None, ge=1, le=1000)
    onboarding_completed: bool | None = None

    @field_validator("favorite_genres", "favorite_authors", "reading_interests", "preferred_languages")
    @classmethod
    def _clean(cls, v):
        if v is None:
            return v
        return list(dict.fromkeys(s.strip()[:80] for s in v if s and s.strip()))


class NotificationPrefsUpdate(BaseModel):
    email_security: bool | None = None
    email_reading_reminders: bool | None = None
    inapp_reading_reminders: bool | None = None
    inapp_product_updates: bool | None = None


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    subtitle: str | None = Field(None, max_length=500)
    authors: list[str] = Field(min_length=1, max_length=20)
    genres: list[str] = Field(default_factory=list, max_length=20)
    description: str | None = Field(None, max_length=10000)
    language: str = Field("en", max_length=12)
    page_count: int | None = Field(None, ge=1, le=50000)
    publication_year: int | None = Field(None, ge=-3000, le=2100)
    published_date: str | None = Field(None, max_length=32)
    publisher: str | None = Field(None, max_length=200)
    isbn_10: str | None = Field(None, max_length=20)
    isbn_13: str | None = Field(None, max_length=20)
    edition_name: str | None = Field(None, max_length=120)


class BookPatch(BookIn):
    title: str | None = Field(None, min_length=1, max_length=500)
    authors: list[str] | None = Field(None, min_length=1, max_length=20)
    genres: list[str] | None = None
    language: str | None = None


class IsbnImportIn(BaseModel):
    isbn: str = Field(min_length=10, max_length=20)


class RatingIn(BaseModel):
    rating: int = Field(ge=1, le=5)


class ReviewIn(BaseModel):
    body: str = Field(min_length=3, max_length=5000)


class ReportIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class LibraryAdd(BaseModel):
    book_id: uuid.UUID
    status: ReadingStatus = "want_to_read"


class LibraryPatch(BaseModel):
    status: ReadingStatus | None = None
    current_page: int | None = Field(None, ge=0, le=50000)
    progress_percent: float | None = Field(None, ge=0, le=100)
    notes: str | None = Field(None, max_length=5000)
    started_at: date | None = None
    finished_at: date | None = None
    rating: int | None = Field(None, ge=1, le=5)


class ProgressIn(BaseModel):
    current_page: int | None = Field(None, ge=0, le=50000)
    progress_percent: float | None = Field(None, ge=0, le=100)
    note: str | None = Field(None, max_length=500)


class GoalIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int | None = Field(None, ge=1, le=12)
    target_books: int = Field(ge=1, le=1000)


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(None, max_length=500)
    is_public: bool = False


class CollectionPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    description: str | None = Field(None, max_length=500)
    is_public: bool | None = None


class CollectionBookIn(BaseModel):
    book_id: uuid.UUID


class RecognizeIn(BaseModel):
    scan_id: uuid.UUID


class ConfirmIn(BaseModel):
    book_id: uuid.UUID
    add_to_library: bool = True
    status: ReadingStatus = "want_to_read"


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


class AdminUserPatch(BaseModel):
    is_active: bool | None = None
    roles: list[Literal["user", "moderator", "admin"]] | None = None


class ReportResolve(BaseModel):
    status: Literal["resolved", "dismissed"]
    note: str | None = Field(None, max_length=500)
    hide_content: bool = False


class SettingIn(BaseModel):
    value: object
