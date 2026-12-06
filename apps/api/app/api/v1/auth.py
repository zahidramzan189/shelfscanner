from __future__ import annotations

import secrets
import uuid

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, client_ip, csrf_protect, get_auth, limit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import Forbidden, Unauthorized
from app.core.security import ACCESS_COOKIE, CSRF_COOKIE, REFRESH_COOKIE, decode_access_token
from app.models import RefreshSession, UserPreferences
from app.schemas.auth import (ChangePasswordIn, EmailIn, LoginIn, MessageOut, RegisterIn, ResetPasswordIn,
                              SessionOut, TokenIn, UserOut)
from app.services import auth as svc
from app.services.platform import platform_value
from app.services.presenters import user_out

router = APIRouter(prefix="/auth", tags=["auth"])
REFRESH_PATH = "/api/v1/auth"


def _set_auth_cookies(response: Response, access: str, refresh: str, remember: bool) -> None:
    s = get_settings()
    common = {"secure": s.cookie_secure, "samesite": "lax", "domain": s.cookie_domain}
    response.set_cookie(ACCESS_COOKIE, access, httponly=True, max_age=s.access_token_minutes * 60, path="/", **common)
    response.set_cookie(REFRESH_COOKIE, refresh, httponly=True, path=REFRESH_PATH,
                        max_age=s.refresh_token_days * 86400 if remember else None, **common)
    response.set_cookie(CSRF_COOKIE, secrets.token_urlsafe(32), httponly=False, path="/",
                        max_age=s.refresh_token_days * 86400 if remember else None, **common)


def _clear_auth_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(ACCESS_COOKIE, path="/", domain=s.cookie_domain)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, domain=s.cookie_domain)
    response.delete_cookie(CSRF_COOKIE, path="/", domain=s.cookie_domain)


def _me(db: Session, user) -> dict:
    return user_out(user, db.get(UserPreferences, user.id))


@router.post("/register", status_code=201, response_model=UserOut,
             dependencies=[Depends(limit("register", "rate_limit_register"))])
def register(data: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    if not platform_value(db, "registration_open", True):
        raise Forbidden("Registration is currently closed", code="registration_closed")
    user = svc.register(db, data, client_ip(request))
    access, refresh, _ = svc.create_session(db, user, False, request.headers.get("user-agent"), client_ip(request))
    _set_auth_cookies(response, access, refresh, False)
    return _me(db, user)


@router.post("/login", response_model=UserOut, dependencies=[Depends(limit("login", "rate_limit_login"))])
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = svc.authenticate(db, data.identifier, data.password, client_ip(request))
    access, refresh, _ = svc.create_session(db, user, data.remember_me, request.headers.get("user-agent"), client_ip(request))
    _set_auth_cookies(response, access, refresh, data.remember_me)
    return _me(db, user)


@router.post("/refresh", response_model=UserOut, dependencies=[Depends(limit("refresh", "rate_limit_login"))])
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise Unauthorized("Session expired", code="session_expired")
    csrf_protect(request)
    try:
        access, new_refresh, sess, user = svc.rotate_session(db, token, client_ip(request))
    except Unauthorized:
        _clear_auth_cookies(response)
        raise
    _set_auth_cookies(response, access, new_refresh, sess.remember_me)
    return _me(db, user)


@router.post("/logout", response_model=MessageOut)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    payload = decode_access_token(request.cookies.get(ACCESS_COOKIE) or "")
    if payload:
        csrf_protect(request)
        svc.revoke_session(db, uuid.UUID(payload["sid"]), uuid.UUID(payload["sub"]))
    _clear_auth_cookies(response)
    return {"message": "Signed out"}


@router.post("/verify-email", response_model=UserOut)
def verify_email(data: TokenIn, db: Session = Depends(get_db)):
    return _me(db, svc.verify_email(db, data.token))


@router.post("/resend-verification", response_model=MessageOut,
             dependencies=[Depends(limit("password_email", "rate_limit_password_email"))])
def resend_verification(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    if ctx.user.email_verified_at:
        return {"message": "Your email is already verified"}
    svc.send_verification(db, ctx.user)
    return {"message": "Verification email sent"}


@router.post("/forgot-password", response_model=MessageOut,
             dependencies=[Depends(limit("password_email", "rate_limit_password_email"))])
def forgot_password(data: EmailIn, request: Request, db: Session = Depends(get_db)):
    svc.request_password_reset(db, data.email, client_ip(request))
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", response_model=MessageOut,
             dependencies=[Depends(limit("password_email", "rate_limit_password_email"))])
def reset_password(data: ResetPasswordIn, request: Request, response: Response, db: Session = Depends(get_db)):
    svc.reset_password(db, data.token, data.password, client_ip(request))
    _clear_auth_cookies(response)
    return {"message": "Password updated. Please sign in with your new password."}


@router.get("/me", response_model=UserOut)
def me(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    return _me(db, ctx.user)


@router.post("/change-password", response_model=MessageOut)
def change_password(data: ChangePasswordIn, request: Request, ctx: AuthContext = Depends(get_auth),
                    db: Session = Depends(get_db)):
    svc.change_password(db, ctx.user, data.current_password, data.new_password, ctx.session_id, client_ip(request))
    return {"message": "Password changed. Other sessions were signed out."}


@router.get("/sessions", response_model=list[SessionOut])
def sessions(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    rows = db.scalars(select(RefreshSession).where(RefreshSession.user_id == ctx.user.id, RefreshSession.revoked_at.is_(None),
                                                   RefreshSession.expires_at > svc._now())
                      .order_by(RefreshSession.last_used_at.desc())).all()
    return [SessionOut(id=r.id, user_agent=r.user_agent, ip_address=r.ip_address, created_at=r.created_at,
                       last_used_at=r.last_used_at, expires_at=r.expires_at, current=r.id == ctx.session_id) for r in rows]


@router.delete("/sessions/{session_id}", response_model=MessageOut)
def revoke(session_id: uuid.UUID, ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    svc.revoke_session(db, session_id, ctx.user.id)
    return {"message": "Session signed out"}


@router.post("/sessions/revoke-others", response_model=MessageOut)
def revoke_others(ctx: AuthContext = Depends(get_auth), db: Session = Depends(get_db)):
    svc.revoke_all(db, ctx.user.id, except_id=ctx.session_id)
    return {"message": "All other sessions signed out"}
