"""Seed the database for development / demos.

    python -m app.seed                         # catalog + model registry
    python -m app.seed --admin-email a@b.c     # also create/promote an admin (password from SEED_ADMIN_PASSWORD)
    python -m app.seed --demo-users 20         # synthetic readers so collaborative filtering has data (DEV ONLY)

The catalog comes from ai/datasets/seed_catalog.json. Covers are *synthetic*
renders (ai/datasets/synthetic_covers.py) because real cover art is copyrighted;
every seeded book is marked ``metadata_source='seed:curated'`` and every cover
``source='synthetic'`` so sample data is always distinguishable from real data.
Idempotent: re-running skips books that already exist.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

import app  # noqa: F401
from ai.datasets.synthetic_covers import cover_png_bytes
from ai.inference.registry import active_models
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (ModelVersion, NotificationPreferences, Role, User, UserBook, UserFavorite, UserPreferences,
                        UserProfile)
from app.services import catalog

# Repo layout (apps/api/app/seed.py → repo root) or Docker layout (/app/app/seed.py → /app).
REPO = next(p for p in Path(__file__).resolve().parents if (p / "ai" / "datasets").exists())
CATALOG = REPO / "ai" / "datasets" / "seed_catalog.json"


def seed_catalog(db, with_covers: bool = True, recreate_covers: bool = False) -> int:
    data = json.loads(CATALOG.read_text())["books"]
    created = 0
    for b in data:
        existing = catalog.find_duplicate(db, b["title"], b["authors"])
        if existing:
            if recreate_covers and existing.metadata_source == "seed:curated":
                catalog.attach_cover(db, existing, cover_png_bytes(b["title"], b["authors"][0]), source="synthetic")
            continue
        book = catalog.upsert_book(db, title=b["title"], authors=b["authors"], genres=b["genres"],
                                   description=b["description"], publication_year=b["year"], language="en",
                                   metadata_source="seed:curated",
                                   attribution="ShelfScanner curated development catalog (summaries CC0)")
        if with_covers:
            catalog.attach_cover(db, book, cover_png_bytes(b["title"], b["authors"][0]), source="synthetic")
        created += 1
    db.commit()
    return created


def seed_models(db) -> None:
    metrics_files = {"recognition-pipeline": REPO / "docs" / "eval_recognition.json",
                     "hybrid-recommender": REPO / "docs" / "eval_recommendations.json"}
    entries = active_models() + [{"name": "hybrid-recommender", "version": "1.0", "kind": "recommendation"}]
    for m in entries:
        row = db.scalar(select(ModelVersion).where(ModelVersion.name == m["name"], ModelVersion.version == m["version"]))
        if not row:
            row = ModelVersion(name=m["name"], version=m["version"], kind=m["kind"])
            db.add(row)
        f = metrics_files.get(m["name"])
        if f and f.exists():
            row.metrics = json.loads(f.read_text())
            row.notes = "Metrics from the evaluation harness on synthetic data (see docs/MODEL_EVALUATION.md)."
    db.commit()


def ensure_user(db, email: str, username: str, name: str, password: str, roles: list[str], verified: bool = True) -> User:
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        u = User(email=email, username=username, password_hash=hash_password(password),
                 email_verified_at=datetime.now(timezone.utc) if verified else None)
        u.profile = UserProfile(full_name=name)
        db.add(u)
        db.flush()
        db.add_all([UserPreferences(user_id=u.id), NotificationPreferences(user_id=u.id)])
    u.roles = list(db.scalars(select(Role).where(Role.name.in_(set(roles) | {"user"}))))
    db.commit()
    return u


def seed_demo_users(db, n: int) -> None:
    """Synthetic readers (clearly named demo_reader_*) with genre-biased libraries. Development only."""
    from app.models import Book
    books = db.scalars(select(Book).where(Book.deleted_at.is_(None))).all()
    by_genre: dict[str, list] = {}
    for b in books:
        for g in b.genres:
            by_genre.setdefault(g.name, []).append(b)
    r = random.Random(42)
    pw = os.getenv("SEED_DEMO_PASSWORD") or os.urandom(12).hex()
    for i in range(n):
        u = ensure_user(db, f"demo_reader_{i}@example.invalid", f"demo_reader_{i}", f"Demo Reader {i}", pw + "Aa1!", [])
        if db.scalar(select(UserBook.id).where(UserBook.user_id == u.id)):
            continue
        favs = r.sample(sorted(by_genre), 2)
        pool = list({b.id: b for g in favs for b in by_genre[g]}.values())
        for b in r.sample(pool, min(len(pool), r.randint(4, 9))):
            status = r.choice(["completed", "completed", "reading", "want_to_read"])
            ub = UserBook(user_id=u.id, book_id=b.id, status=status, source="manual")
            if status == "completed":
                ub.finished_at = date.today() - timedelta(days=r.randint(1, 300))
                ub.progress_percent = 100
            db.add(ub)
            if r.random() < 0.3:
                db.add(UserFavorite(user_id=u.id, book_id=b.id))
    db.commit()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-covers", action="store_true")
    ap.add_argument("--recreate-covers", action="store_true",
                    help="re-render synthetic covers for already-seeded books (e.g. after installing fonts)")
    ap.add_argument("--admin-email")
    ap.add_argument("--admin-username", default="admin")
    ap.add_argument("--demo-users", type=int, default=0)
    args = ap.parse_args()
    with SessionLocal() as db:
        n = seed_catalog(db, with_covers=not args.no_covers, recreate_covers=args.recreate_covers)
        print(f"catalog: {n} books created")
        seed_models(db)
        print("model registry updated")
        if args.admin_email:
            pw = os.getenv("SEED_ADMIN_PASSWORD")
            if not pw:
                raise SystemExit("Set SEED_ADMIN_PASSWORD to create the admin user")
            ensure_user(db, args.admin_email.lower(), args.admin_username, "Administrator", pw, ["admin"])
            print(f"admin: {args.admin_email}")
        if args.demo_users:
            seed_demo_users(db, args.demo_users)
            print(f"demo users: {args.demo_users} (synthetic, for development only)")


if __name__ == "__main__":
    main()
