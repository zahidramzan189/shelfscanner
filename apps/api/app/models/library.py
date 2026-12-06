from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, utcnow
from app.models.book import Book

READING_STATUSES = ("want_to_read", "reading", "completed", "abandoned")


class UserBook(Base, TimestampMixin):
    __tablename__ = "user_books"
    __table_args__ = (
        UniqueConstraint("user_id", "book_id", name="uq_user_books_user_book"),
        CheckConstraint(f"status IN {READING_STATUSES}", name="status_valid"),
        CheckConstraint("progress_percent IS NULL OR (progress_percent >= 0 AND progress_percent <= 100)", name="progress_range"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="want_to_read", index=True)
    current_page: Mapped[int | None] = mapped_column(Integer)
    progress_percent: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[date | None] = mapped_column(Date)
    finished_at: Mapped[date | None] = mapped_column(Date, index=True)
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual | scan
    book: Mapped[Book] = relationship(lazy="joined")


class UserFavorite(Base):
    __tablename__ = "user_favorites"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    book: Mapped[Book] = relationship(lazy="joined")


class UserCollection(Base, TimestampMixin):
    __tablename__ = "user_collections"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_user_collections_user_name"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(500))
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    items: Mapped[list[CollectionBook]] = relationship(cascade="all, delete-orphan", lazy="selectin",
                                                       order_by="CollectionBook.added_at.desc()")


class CollectionBook(Base):
    __tablename__ = "collection_books"
    collection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_collections.id", ondelete="CASCADE"), primary_key=True)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True, index=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    book: Mapped[Book] = relationship(lazy="joined")


class ReadingProgress(Base):
    """Append-only log of progress updates (drives the reading activity chart)."""
    __tablename__ = "reading_progress"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user_books.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    page: Mapped[int | None] = mapped_column(Integer)
    percent: Mapped[float | None] = mapped_column(Float)
    pages_read: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(String(500))
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ReadingGoal(Base, TimestampMixin):
    __tablename__ = "reading_goals"
    __table_args__ = (UniqueConstraint("user_id", "year", "month", name="uq_reading_goals_user_period"),
                      CheckConstraint("target_books > 0", name="target_positive"))
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    year: Mapped[int] = mapped_column(Integer)
    month: Mapped[int | None] = mapped_column(Integer)  # NULL = yearly goal
    target_books: Mapped[int] = mapped_column(Integer)
