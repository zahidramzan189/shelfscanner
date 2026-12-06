"""Authentication domain logic. Routers stay thin; all security decisions live here."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Conflict, Unauthorized
from app.core.security import (DUMMY_HASH, create_access_token, hash_password, hash_token, new_opaque_token,
                               password_problems, verify_password)
from app.models import (EmailVerificationToken, NotificationPreferences, PasswordResetToken, RefreshSession, Role,
                        User, UserPreferences, UserProfile)
from app.schemas.auth import RegisterIn
from app.services import email as mail
from app.services.audit import audit
from app.services.notifications import notify


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def ensure_password_ok(password: str, email: str, username: str) -> None:
    problems = password_problems(password, email=email, username=username)
    if problems:
        raise AppError("Password does not meet requirements", code="weak_password",
                       status_code=422, details=[{"field": "password", "message": p} for p in problems])


def register(db: Session, data: RegisterIn, ip: str | None) -> User:
    email = data.email.lower().strip()
    ensure_password_ok(data.password, email, data.username)
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise Conflict("An account with this email already exists", code="email_taken")
    if db.scalar(select(User.id).where(func.lower(User.username) == data.username.lower())):
        raise Conflict("This username is taken", code="username_taken")
    user = User(email=email, username=data.username, password_hash=hash_password(data.password),
                terms_accepted_at=_now())
    user.profile = UserProfile(full_name=data.full_name)
    role = db.scalar(select(Role).where(Role.name == "user"))
    if role:
        user.roles.append(role)
    db.add(user)
    db.flush()
    db.add_all([UserPreferences(user_id=user.id), NotificationPreferences(user_id=user.id)])
    send_verification(db, user)
    notify(db, user.id, "welcome", "Welcome to ShelfScanner",
           "Scan your first book or set your reading preferences to get personalised recommendations.", "/onboarding")
    notify(db, user.id, "verify_email", "Verify your email",
           "We've sent you a verification link. Verify to unlock scanning and the AI assistant.", "/settings/security")
    audit(db, "auth.register", actor_id=user.id, target_type="user", target_id=user.id, ip=ip)
    return user


def send_verification(db: Session, user: User) -> None:
    db.execute(update(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id,
                                                    EmailVerificationToken.used_at.is_(None))
               .values(used_at=_now()))  # invalidate older links
    token = new_opaque_token()
    db.add(EmailVerificationToken(user_id=user.id, token_hash=hash_token(token),
                                  expires_at=_now() + timedelta(hours=get_settings().email_token_hours)))
    mail.verification_email(user.email, user.profile.full_name, token)


def verify_email(db: Session, token: str) -> User:
    row = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash == hash_token(token)))
    if not row or row.used_at or _aware(row.expires_at) < _now():
        raise AppError("This verification link is invalid or has expired", code="invalid_token")
    row.used_at = _now()
    user = db.get(User, row.user_id)
    if user.email_verified_at is None:
        user.email_verified_at = _now()
    audit(db, "auth.verify_email", actor_id=user.id, target_type="user", target_id=user.id)
    return user


def authenticate(db: Session, identifier: str, password: str, ip: str | None) -> User:
    s = get_settings()
    ident = identifier.strip().lower()
    user = db.scalar(select(User).where(or_(func.lower(User.email) == ident, func.lower(User.username) == ident),
                                        User.deleted_at.is_(None)))
    generic = Unauthorized("Invalid email/username or password", code="invalid_credentials")
    if user is None:
        verify_password(password, DUMMY_HASH)  # equalise timing to avoid user enumeration
        raise generic
    if user.locked_until and _aware(user.locked_until) > _now():
        raise AppError("Account temporarily locked after repeated failed logins. Try again later.",
                       code="account_locked", status_code=423)
    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= s.login_max_failures:
            user.locked_until = _now() + timedelta(minutes=s.login_lockout_minutes)
            user.failed_login_count = 0
            audit(db, "auth.lockout", actor_id=user.id, target_type="user", target_id=user.id, ip=ip)
            notify(db, user.id, "security", "Account temporarily locked",
                   "Several failed sign-in attempts were made on your account.", "/settings/security")
        audit(db, "auth.login_failed", actor_id=user.id, ip=ip)
        db.commit()  # persist the failure counter even though we raise
        raise generic
    if not user.is_active:
        raise AppError("This account has been deactivated", code="account_inactive", status_code=403)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = _now()
    return user


def create_session(db: Session, user: User, remember_me: bool, user_agent: str | None, ip: str | None) -> tuple[str, str, RefreshSession]:
    s = get_settings()
    refresh = new_opaque_token()
    life = timedelta(days=s.refresh_token_days) if remember_me else timedelta(hours=s.session_refresh_hours)
    sess = RefreshSession(user_id=user.id, token_hash=hash_token(refresh), remember_me=remember_me,
                          user_agent=(user_agent or "")[:255], ip_address=ip, expires_at=_now() + life)
    db.add(sess)
    db.flush()
    audit(db, "auth.login", actor_id=user.id, target_type="session", target_id=sess.id, ip=ip)
    return create_access_token(str(user.id), user.role_names, str(sess.id)), refresh, sess


def rotate_session(db: Session, refresh_token: str, ip: str | None) -> tuple[str, str, RefreshSession, User]:
    h = hash_token(refresh_token)
    sess = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == h))
    if sess is None:
        # Reuse of an already-rotated token ⇒ likely theft: revoke every session of that user.
        stolen = db.scalar(select(RefreshSession).where(RefreshSession.previous_token_hash == h))
        if stolen:
            revoke_all(db, stolen.user_id)
            audit(db, "auth.refresh_reuse_detected", actor_id=stolen.user_id, ip=ip)
            db.commit()
        raise Unauthorized("Session expired", code="session_expired")
    if sess.revoked_at or _aware(sess.expires_at) < _now():
        raise Unauthorized("Session expired", code="session_expired")
    user = db.get(User, sess.user_id)
    if not user or not user.is_active or user.deleted_at:
        raise Unauthorized("Session expired", code="session_expired")
    new_refresh = new_opaque_token()
    sess.previous_token_hash, sess.token_hash = sess.token_hash, hash_token(new_refresh)
    sess.last_used_at = _now()
    return create_access_token(str(user.id), user.role_names, str(sess.id)), new_refresh, sess, user


def revoke_session(db: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> None:
    db.execute(update(RefreshSession).where(RefreshSession.id == session_id, RefreshSession.user_id == user_id,
                                            RefreshSession.revoked_at.is_(None)).values(revoked_at=_now()))


def revoke_all(db: Session, user_id: uuid.UUID, except_id: uuid.UUID | None = None) -> None:
    q = update(RefreshSession).where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
    if except_id:
        q = q.where(RefreshSession.id != except_id)
    db.execute(q.values(revoked_at=_now()))


def session_is_active(db: Session, session_id: str) -> bool:
    try:
        sid = uuid.UUID(session_id)
    except (ValueError, TypeError):
        return False
    sess = db.get(RefreshSession, sid)
    return bool(sess and not sess.revoked_at and _aware(sess.expires_at) > _now())


def request_password_reset(db: Session, email: str, ip: str | None) -> None:
    """Always succeeds from the caller's perspective (no account enumeration)."""
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower(), User.deleted_at.is_(None)))
    if not user or not user.is_active:
        return
    db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
               .values(used_at=_now()))
    token = new_opaque_token()
    db.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token),
                              expires_at=_now() + timedelta(minutes=get_settings().reset_token_minutes)))
    mail.password_reset_email(user.email, user.profile.full_name, token)
    audit(db, "auth.password_reset_requested", actor_id=user.id, ip=ip)


def reset_password(db: Session, token: str, password: str, ip: str | None) -> User:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    if not row or row.used_at or _aware(row.expires_at) < _now():
        raise AppError("This reset link is invalid or has expired", code="invalid_token")
    user = db.get(User, row.user_id)
    ensure_password_ok(password, user.email, user.username)
    row.used_at = _now()
    user.password_hash = hash_password(password)
    user.password_changed_at = _now()
    user.failed_login_count, user.locked_until = 0, None
    if user.email_verified_at is None:
        user.email_verified_at = _now()  # possession of the inbox is proven
    revoke_all(db, user.id)
    notify(db, user.id, "security", "Password changed", "Your password was reset and all sessions were signed out.")
    mail.security_email(user.email, user.profile.full_name, "password reset")
    audit(db, "auth.password_reset", actor_id=user.id, ip=ip)
    return user


def change_password(db: Session, user: User, current: str, new: str, session_id: uuid.UUID | None, ip: str | None) -> None:
    if not verify_password(current, user.password_hash):
        raise AppError("Current password is incorrect", code="invalid_password", status_code=400)
    if verify_password(new, user.password_hash):
        raise AppError("New password must differ from the current one", code="same_password", status_code=400)
    ensure_password_ok(new, user.email, user.username)
    user.password_hash = hash_password(new)
    user.password_changed_at = _now()
    revoke_all(db, user.id, except_id=session_id)
    notify(db, user.id, "security", "Password changed", "Your password was changed. Other sessions were signed out.")
    mail.security_email(user.email, user.profile.full_name, "password changed")
    audit(db, "auth.password_changed", actor_id=user.id, ip=ip)
