"""Background jobs. Run continuously with ``python -m app.workers.scheduler`` (one instance),
or trigger a single job: ``python -m app.workers.scheduler --once cleanup_scan_images``.
Every run is recorded in ``background_jobs`` and visible in the admin System page."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import (ApiRequestLog, BackgroundJob, EmailVerificationToken, Notification, NotificationPreferences,
                        PasswordResetToken, ReadingGoal, RefreshSession, ScanHistory, User, UserBook)
from app.services import email as mail
from app.services.notifications import notify
from app.services.platform import platform_value
from app.services.storage import get_storage

log = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def cleanup_scan_images(db) -> dict:
    """Enforce the scan-image retention policy: delete image files, keep the recognition record."""
    days = platform_value(db, "scan_image_retention_days", get_settings().scan_image_retention_days)
    cutoff = _now() - timedelta(days=int(days))
    storage, n = get_storage(), 0
    for scan in db.scalars(select(ScanHistory).where(ScanHistory.created_at < cutoff, ScanHistory.image_key.is_not(None))):
        for key in (scan.image_key, scan.thumb_key):
            if key:
                storage.delete(key)
        scan.image_key = scan.thumb_key = None
        scan.image_deleted_at = _now()
        n += 1
    return {"retention_days": days, "images_deleted": n}


def purge_expired_tokens(db) -> dict:
    now = _now()
    a = db.execute(delete(EmailVerificationToken).where(EmailVerificationToken.expires_at < now - timedelta(days=7))).rowcount
    b = db.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at < now - timedelta(days=7))).rowcount
    c = db.execute(delete(RefreshSession).where(RefreshSession.expires_at < now - timedelta(days=7))).rowcount
    d = db.execute(delete(ApiRequestLog).where(ApiRequestLog.created_at < now - timedelta(days=90))).rowcount
    e = db.execute(delete(Notification).where(Notification.created_at < now - timedelta(days=365),
                                              Notification.read_at.is_not(None))).rowcount
    return {"verification_tokens": a, "reset_tokens": b, "sessions": c, "api_logs": d, "notifications": e}


def reading_reminders(db) -> dict:
    """Weekly nudge for readers who have a book in progress but haven't logged progress in 7 days.
    Idempotent per week: skips users who already got a reminder in the last 6 days."""
    week_ago = _now() - timedelta(days=7)
    sent = 0
    stale = db.execute(select(UserBook.user_id, func.count()).where(UserBook.status == "reading",
                                                                   UserBook.updated_at < week_ago)
                       .group_by(UserBook.user_id)).all()
    for user_id, count in stale:
        recent = db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.type == "reading_reminder",
                                                         Notification.created_at > _now() - timedelta(days=6)))
        if recent:
            continue
        if notify(db, user_id, "reading_reminder", "Pick up where you left off",
                  f"You have {count} book{'s' if count > 1 else ''} in progress. Log a few pages to keep your streak going.",
                  "/reading"):
            sent += 1
        prefs = db.get(NotificationPreferences, user_id)
        user = db.get(User, user_id)
        if prefs and prefs.email_reading_reminders and user and user.email_verified_at:
            mail.send_email(user.email, "Your books are waiting",
                            f"You have {count} book(s) in progress on ShelfScanner. Visit {mail.link('/reading')}")
    return {"reminders_sent": sent}


def goal_check(db) -> dict:
    """Monthly-goal nudges during the last week of a month."""
    today = date.today()
    if (today + timedelta(days=7)).month == today.month:
        return {"skipped": "not last week of month"}
    n = 0
    for g in db.scalars(select(ReadingGoal).where(ReadingGoal.year == today.year, ReadingGoal.month == today.month)):
        done = db.scalar(select(func.count()).select_from(UserBook).where(
            UserBook.user_id == g.user_id, UserBook.status == "completed",
            UserBook.finished_at >= date(today.year, today.month, 1)))
        if done < g.target_books and notify(db, g.user_id, "goal", "Monthly goal check-in",
                                            f"{done} of {g.target_books} books finished this month.", "/reading"):
            n += 1
    return {"notified": n}


JOBS = {"cleanup_scan_images": cleanup_scan_images, "purge_expired_tokens": purge_expired_tokens,
        "reading_reminders": reading_reminders, "goal_check": goal_check}


def run_job(name: str) -> dict:
    with SessionLocal() as db:
        job = BackgroundJob(name=name, status="running")
        db.add(job)
        db.commit()
        try:
            details = JOBS[name](db)
            job.status, job.details = "succeeded", details
        except Exception as exc:
            db.rollback()
            job = db.get(BackgroundJob, job.id)
            job.status, job.error = "failed", f"{type(exc).__name__}: {exc}"[:500]
            log.exception("job %s failed", name)
            details = {}
        job.finished_at = _now()
        db.commit()
        return details
