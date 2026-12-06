"""FastAPI dependencies: DB session, authentication, CSRF, authorization, rate limits, pagination."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session

from app.core import rate_limit
from app.core.database import get_db
from app.core.errors import Forbidden, Unauthorized
from app.core.security import ACCESS_COOKIE, CSRF_COOKIE, CSRF_HEADER, csrf_matches, decode_access_token
from app.models import User
from app.services.auth import session_is_active

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def client_ip(request: Request) -> str:
    # Behind a reverse proxy uvicorn's --proxy-headers sets request.client from X-Forwarded-For.
    return request.client.host if request.client else "unknown"


def csrf_protect(request: Request) -> None:
    """Double-submit-cookie CSRF check for state-changing requests made with cookie auth."""
    if request.method in SAFE_METHODS:
        return
    if not csrf_matches(request.cookies.get(CSRF_COOKIE), request.headers.get(CSRF_HEADER)):
        raise Forbidden("Missing or invalid CSRF token", code="csrf_failed")


@dataclass
class AuthContext:
    user: User
    session_id: uuid.UUID


def get_auth(request: Request, db: Session = Depends(get_db)) -> AuthContext:
    token = request.cookies.get(ACCESS_COOKIE)
    payload = decode_access_token(token) if token else None
    if not payload:
        raise Unauthorized("Authentication required", code="not_authenticated")
    # Check the session is still live so logout / "sign out everywhere" take effect immediately.
    if not session_is_active(db, payload.get("sid")):
        raise Unauthorized("Session expired", code="session_expired")
    user = db.get(User, uuid.UUID(payload["sub"]))
    if not user or not user.is_active or user.deleted_at:
        raise Unauthorized("Authentication required", code="not_authenticated")
    request.state.user_id = user.id
    csrf_protect(request)
    return AuthContext(user=user, session_id=uuid.UUID(payload["sid"]))


def current_user(ctx: AuthContext = Depends(get_auth)) -> User:
    return ctx.user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    try:
        return get_auth(request, db).user
    except (Unauthorized, Forbidden):
        return None


def verified_user(user: User = Depends(current_user)) -> User:
    if user.email_verified_at is None:
        raise Forbidden("Please verify your email address to use this feature", code="email_not_verified")
    return user


def require_permission(*codes: str):
    def dep(user: User = Depends(current_user)) -> User:
        if not set(codes) <= user.permission_codes:
            raise Forbidden("You do not have permission to perform this action", code="permission_denied")
        return user
    return dep


def limit(bucket: str, setting_name: str, by_user: bool = False):
    def dep(request: Request) -> None:
        from app.core.config import get_settings
        ident = str(getattr(request.state, "user_id", "")) if by_user else client_ip(request)
        rate_limit.check(bucket, ident or client_ip(request), getattr(get_settings(), setting_name))
    return dep


@dataclass
class Page:
    page: int
    size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


def pagination(page: int = Query(1, ge=1, le=10_000), size: int = Query(20, ge=1, le=100)) -> Page:
    return Page(page, size)
