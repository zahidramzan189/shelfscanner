"""Test harness: a real PostgreSQL test database migrated with Alembic (no mocks of the DB)."""
from __future__ import annotations

import os
import re
import tempfile

os.environ.setdefault("TEST_DATABASE_URL", "postgresql+psycopg://shelf:shelf@localhost:5432/shelfscanner_test")
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_BACKEND"] = "memory"
os.environ["STORAGE_LOCAL_DIR"] = tempfile.mkdtemp(prefix="shelfscanner-test-")
os.environ["METADATA_PROVIDERS"] = ""  # tests must not depend on the network
os.environ["LLM_PROVIDER"] = "none"
os.environ.pop("REDIS_URL", None)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

import app  # noqa: E402,F401
from app.core import rate_limit  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.services import email as mail  # noqa: E402

API_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
KEEP = {"roles", "permissions", "role_permissions", "alembic_version"}


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(os.path.join(API_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(API_DIR, "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_db():
    yield
    tables = [t for t in Base.metadata.tables if t not in KEEP]
    with engine.begin() as c:
        c.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    mail.OUTBOX.clear()
    rate_limit.backend().reset()
    from app.services.catalog import CatalogCache
    from app.services.recommendations import invalidate
    CatalogCache.invalidate()
    invalidate()


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


class ApiClient(TestClient):
    """TestClient that mirrors the browser: sends the CSRF cookie back as a header."""

    def request(self, method, url, **kw):
        token = self.cookies.get("ss_csrf")
        if token:
            kw["headers"] = {**(kw.get("headers") or {}), "X-CSRF-Token": token}
        return super().request(method, url, **kw)


@pytest.fixture
def client():
    from app.main import app as fastapi_app
    with ApiClient(fastapi_app) as c:
        yield c


def new_client():
    from app.main import app as fastapi_app
    return ApiClient(fastapi_app)


PASSWORD = "Str0ng-Passphrase!"


def register(c, username="reader", email=None, verify=True):
    r = c.post("/api/v1/auth/register", json={
        "full_name": "Test Reader", "username": username, "email": email or f"{username}@example.com",
        "password": PASSWORD, "confirm_password": PASSWORD, "accept_terms": True})
    assert r.status_code == 201, r.text
    if verify:
        token = last_token("verify-email")
        assert c.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    return r.json()


def last_token(kind: str) -> str:
    for m in reversed(mail.OUTBOX):
        match = re.search(rf"/{kind}\?token=([\w\-]+)", m.text)
        if match:
            return match.group(1)
    raise AssertionError(f"no {kind} email sent")


def make_admin(username: str, role: str = "admin"):
    from sqlalchemy import select
    from app.models import Role, User
    with SessionLocal() as s:
        u = s.scalar(select(User).where(User.username == username))
        u.roles = list(s.scalars(select(Role).where(Role.name.in_(["user", role]))))
        s.commit()


@pytest.fixture
def seeded(db):
    """A small catalog with synthetic covers (the same generator the seed script uses)."""
    from ai.datasets.synthetic_covers import cover_png_bytes
    from app.services import catalog
    rows = [
        ("Dune", ["Frank Herbert"], ["Science Fiction"], "Desert planet politics, ecology and religion."),
        ("Neuromancer", ["William Gibson"], ["Science Fiction", "Cyberpunk"], "A hacker and a rogue artificial intelligence in cyberspace."),
        ("Pride and Prejudice", ["Jane Austen"], ["Romance", "Classics"], "Marriage, class and first impressions in Regency England."),
        ("Emma", ["Jane Austen"], ["Romance", "Classics"], "A young matchmaker meddles in her neighbours' romances."),
        ("Murder on the Orient Express", ["Agatha Christie"], ["Mystery"], "A detective solves a murder aboard a snowbound train."),
        ("Klara and the Sun", ["Kazuo Ishiguro"], ["Science Fiction", "Literary Fiction"], "An artificial friend with a mind observes love and consciousness."),
    ]
    books = {}
    for title, authors, genres, desc in rows:
        b = catalog.upsert_book(db, title=title, authors=authors, genres=genres, description=desc,
                                publication_year=1900, metadata_source="test")
        catalog.attach_cover(db, b, cover_png_bytes(title, authors[0]), source="synthetic")
        books[title] = b.id
    db.commit()
    return books
