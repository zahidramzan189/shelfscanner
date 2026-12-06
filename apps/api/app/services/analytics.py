"""Aggregations for user dashboards and admin analytics — all computed from real rows."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (ApiRequestLog, Book, BookGenre, Genre, ModelInferenceLog, ReadingGoal, ReadingProgress,
                        RefreshSession, ScanHistory, User, UserBook, UserFavorite)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _day(dt) -> str:
    return (dt.date() if isinstance(dt, datetime) else dt).isoformat()


def _series(days: int, counts: dict[str, float]) -> list[dict]:
    start = _now().date() - timedelta(days=days - 1)
    return [{"date": (start + timedelta(d)).isoformat(), "value": counts.get((start + timedelta(d)).isoformat(), 0)}
            for d in range(days)]


def user_stats(db: Session, user_id: uuid.UUID) -> dict:
    ub_counts = dict(db.execute(select(UserBook.status, func.count()).where(UserBook.user_id == user_id)
                                .group_by(UserBook.status)).all())
    scans_total = db.scalar(select(func.count()).select_from(ScanHistory)
                            .where(ScanHistory.user_id == user_id, ScanHistory.deleted_at.is_(None))) or 0
    favorites = db.scalar(select(func.count()).select_from(UserFavorite).where(UserFavorite.user_id == user_id)) or 0

    since = _now() - timedelta(days=89)
    scan_days = Counter(_day(d) for (d,) in db.execute(select(ScanHistory.created_at).where(
        ScanHistory.user_id == user_id, ScanHistory.created_at >= since, ScanHistory.deleted_at.is_(None))))
    pages_days: Counter = Counter()
    for logged, pages in db.execute(select(ReadingProgress.logged_at, ReadingProgress.pages_read)
                                    .where(ReadingProgress.user_id == user_id, ReadingProgress.logged_at >= since)):
        pages_days[_day(logged)] += pages or 0

    genre_counts = Counter(name for (name,) in db.execute(
        select(Genre.name).join(BookGenre, BookGenre.genre_id == Genre.id)
        .join(UserBook, UserBook.book_id == BookGenre.book_id).where(UserBook.user_id == user_id)))

    year = _now().year
    completed_dates = [d for (d,) in db.execute(select(UserBook.finished_at).where(
        UserBook.user_id == user_id, UserBook.status == "completed", UserBook.finished_at.is_not(None)))]
    monthly = Counter(d.month for d in completed_dates if d.year == year)
    goal = db.scalar(select(ReadingGoal).where(ReadingGoal.user_id == user_id, ReadingGoal.year == year,
                                               ReadingGoal.month.is_(None)))
    month_goals = {g.month: g.target_books for g in db.scalars(select(ReadingGoal).where(
        ReadingGoal.user_id == user_id, ReadingGoal.year == year, ReadingGoal.month.is_not(None)))}
    completed_this_year = sum(monthly.values())
    return {
        "totals": {"scanned": scans_total, "library": sum(ub_counts.values()), "want_to_read": ub_counts.get("want_to_read", 0),
                   "reading": ub_counts.get("reading", 0), "completed": ub_counts.get("completed", 0),
                   "abandoned": ub_counts.get("abandoned", 0), "favorites": favorites},
        "scans_per_day": _series(90, scan_days),
        "pages_per_day": _series(90, pages_days),
        "favorite_genres": [{"genre": g, "count": c} for g, c in genre_counts.most_common(8)],
        "monthly_completed": [{"month": m, "completed": monthly.get(m, 0), "goal": month_goals.get(m)} for m in range(1, 13)],
        "yearly_goal": {"year": year, "target": goal.target_books if goal else None, "completed": completed_this_year,
                        "percent": round(100 * completed_this_year / goal.target_books, 1) if goal else None},
    }


def admin_overview(db: Session) -> dict:
    now = _now()
    d30, d7, d1 = now - timedelta(days=30), now - timedelta(days=7), now - timedelta(days=1)
    users_total = db.scalar(select(func.count()).select_from(User).where(User.deleted_at.is_(None))) or 0
    active_7 = db.scalar(select(func.count(func.distinct(RefreshSession.user_id))).where(RefreshSession.last_used_at >= d7)) or 0
    signups = Counter(_day(d) for (d,) in db.execute(select(User.created_at).where(User.created_at >= d30)))
    scans = db.execute(select(ScanHistory.created_at, ScanHistory.recognition_status, ScanHistory.confirmation_status,
                              ScanHistory.processing_ms, ScanHistory.processing_status).where(ScanHistory.created_at >= d30)).all()
    scan_days = Counter(_day(s[0]) for s in scans)
    status = Counter(s[1] or s[4] for s in scans)
    reviewed = [s for s in scans if s[2] in ("confirmed", "corrected")]
    latencies = sorted(s[3] for s in scans if s[3] is not None)
    lat = db.execute(select(ModelInferenceLog.kind, func.avg(ModelInferenceLog.latency_ms), func.count())
                     .where(ModelInferenceLog.created_at >= d30).group_by(ModelInferenceLog.kind)).all()
    failures = dict(db.execute(select(ModelInferenceLog.kind, func.count()).where(
        ModelInferenceLog.created_at >= d30, ModelInferenceLog.success.is_(False)).group_by(ModelInferenceLog.kind)).all())
    req = db.execute(select(ApiRequestLog.status_code, ApiRequestLog.latency_ms).where(ApiRequestLog.created_at >= d1)).all()
    return {
        "generated_at": now.isoformat(),
        "users": {"total": users_total, "active_7d": active_7,
                  "verified": db.scalar(select(func.count()).select_from(User).where(User.email_verified_at.is_not(None))) or 0,
                  "signups_per_day": _series(30, signups)},
        "catalog": {"books": db.scalar(select(func.count()).select_from(Book).where(Book.deleted_at.is_(None))) or 0},
        "scans": {"last_30d": len(scans), "per_day": _series(30, scan_days), "by_status": dict(status),
                  "user_reviewed": len(reviewed),
                  # Precision of our top guess as judged by users who confirmed/corrected a result.
                  "user_confirmed_accuracy": round(sum(s[2] == "confirmed" for s in reviewed) / len(reviewed), 4) if reviewed else None,
                  "latency_ms_p50": latencies[len(latencies) // 2] if latencies else None,
                  "latency_ms_p95": latencies[int(len(latencies) * 0.95) - 1] if len(latencies) >= 20 else None},
        "inference": [{"kind": k, "avg_latency_ms": round(float(a), 1), "count": c, "failures": failures.get(k, 0)} for k, a, c in lat],
        "api_24h": {"requests": len(req), "errors_5xx": sum(1 for r in req if r[0] >= 500),
                    "errors_4xx": sum(1 for r in req if 400 <= r[0] < 500),
                    "avg_latency_ms": round(sum(r[1] for r in req) / len(req), 1) if req else None},
    }


def today() -> date:
    return _now().date()
