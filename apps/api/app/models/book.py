from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ai.embeddings.image import IMAGE_DIM
from ai.embeddings.text import TEXT_DIM
from app.core.database import Base, TimestampMixin, utcnow
from app.core.types import Embedding


class Author(Base, TimestampMixin):
    __tablename__ = "authors"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    bio: Mapped[str | None] = mapped_column(Text)


class Publisher(Base, TimestampMixin):
    __tablename__ = "publishers"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True)


class Genre(Base):
    __tablename__ = "genres"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)


class BookAuthor(Base):
    __tablename__ = "book_authors"
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True, index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    author: Mapped[Author] = relationship(lazy="joined")


class BookGenre(Base):
    __tablename__ = "book_genres"
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True)
    genre_id: Mapped[int] = mapped_column(ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True, index=True)
    genre: Mapped[Genre] = relationship(lazy="joined")


class Book(Base, TimestampMixin):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("page_count IS NULL OR page_count > 0", name="page_count_positive"),
        CheckConstraint("average_rating IS NULL OR (average_rating >= 0 AND average_rating <= 5)", name="rating_range"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(500), index=True)
    subtitle: Mapped[str | None] = mapped_column(String(500))
    normalized_title: Mapped[str] = mapped_column(String(500), index=True)  # duplicate detection key
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(12), default="en", index=True)
    page_count: Mapped[int | None] = mapped_column(Integer)
    publication_year: Mapped[int | None] = mapped_column(Integer, index=True)
    published_date: Mapped[str | None] = mapped_column(String(32))
    publisher_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("publishers.id", ondelete="SET NULL"))
    average_rating: Mapped[float | None] = mapped_column(Float)          # only when sourced from a provider
    ratings_count: Mapped[int | None] = mapped_column(Integer)
    metadata_source: Mapped[str] = mapped_column(String(64), default="manual")
    source_id: Mapped[str | None] = mapped_column(String(128))
    attribution: Mapped[str | None] = mapped_column(String(255))
    text_embedding: Mapped[object | None] = mapped_column(Embedding(TEXT_DIM))
    text_model: Mapped[str | None] = mapped_column(String(64))
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    publisher: Mapped[Publisher | None] = relationship(lazy="joined")
    author_links: Mapped[list[BookAuthor]] = relationship(order_by=BookAuthor.position, cascade="all, delete-orphan", lazy="selectin")
    genre_links: Mapped[list[BookGenre]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    editions: Mapped[list[BookEdition]] = relationship(back_populates="book", cascade="all, delete-orphan", lazy="selectin")
    images: Mapped[list[BookImage]] = relationship(back_populates="book", cascade="all, delete-orphan", lazy="selectin")

    @property
    def authors(self) -> list[Author]:
        return [l.author for l in self.author_links]

    @property
    def genres(self) -> list[Genre]:
        return [l.genre for l in self.genre_links]

    @property
    def primary_edition(self) -> BookEdition | None:
        return self.editions[0] if self.editions else None

    @property
    def cover(self) -> BookImage | None:
        covers = [i for i in self.images if i.kind == "cover"]
        return next((i for i in covers if i.is_primary), covers[0] if covers else None)


class BookEdition(Base, TimestampMixin):
    __tablename__ = "book_editions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    isbn_10: Mapped[str | None] = mapped_column(String(10), unique=True)
    isbn_13: Mapped[str | None] = mapped_column(String(13), unique=True)
    edition_name: Mapped[str | None] = mapped_column(String(120))
    format: Mapped[str | None] = mapped_column(String(32))
    publisher_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("publishers.id", ondelete="SET NULL"))
    published_date: Mapped[str | None] = mapped_column(String(32))
    page_count: Mapped[int | None] = mapped_column(Integer)
    book: Mapped[Book] = relationship(back_populates="editions")


class BookImage(Base, TimestampMixin):
    __tablename__ = "book_images"
    __table_args__ = (Index("ix_book_images_book_kind", "book_id", "kind"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16), default="cover")  # cover | user_confirmed_scan
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    storage_key: Mapped[str] = mapped_column(String(255))
    thumb_key: Mapped[str | None] = mapped_column(String(255))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str | None] = mapped_column(String(64))
    image_embedding: Mapped[object | None] = mapped_column(Embedding(IMAGE_DIM))
    image_model: Mapped[str | None] = mapped_column(String(64))
    local_features_key: Mapped[str | None] = mapped_column(String(255))
    book: Mapped[Book] = relationship(back_populates="images")


class BookRating(Base, TimestampMixin):
    __tablename__ = "book_ratings"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="rating_1_5"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), primary_key=True, index=True)
    rating: Mapped[int] = mapped_column(Integer)


class BookReview(Base, TimestampMixin):
    __tablename__ = "book_reviews"
    __table_args__ = (UniqueConstraint("user_id", "book_id", name="uq_book_reviews_user_book"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    book_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(Text)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden_reason: Mapped[str | None] = mapped_column(String(255))


__all__ = ["Author", "Publisher", "Genre", "BookAuthor", "BookGenre", "Book", "BookEdition", "BookImage",
           "BookRating", "BookReview", "JSON", "utcnow"]
