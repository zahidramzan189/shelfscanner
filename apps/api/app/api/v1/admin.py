"""Administration API. Every route is authorised server-side by permission, never by UI visibility."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.orm import Session

from ai.inference.registry import active_models, health_check
from app.api.deps import Page, client_ip, pagination, require_permission
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.errors import AppError, NotFound
from app.models import (ApiRequestLog, AuditLog, BackgroundJob, BookReview, ContentReport, ModelVersion,
                        PlatformSetting, Role, ScanHistory, User)
from app.schemas.common import AdminUserPatch, ReportResolve, SettingIn
from app.services.analytics import admin_overview
from app.services.audit import audit
from app.services.auth import revoke_all
from app.services.presenters import user_out
from app.services.storage import get_storage

router = APIRouter(prefix="/admin", tags=["admin"])
ADMIN = Depends(require_permission("admin:access"))

EDITABLE_SETTINGS = {
    "registration_open": bool, "scan_image_retention_days": int, "assistant_daily_message_limit": int,
    "maintenance_banner": str,
}


@router.get("/overview")
def overview(user: User = Depends(require_permission("admin:access", "analytics:read")), db: Session = Depends(get_db)):
    return admin_overview(db)


# ---------------- users
@router.get("/users")
def users(q: str = "", role: str | None = None, page: Page = Depends(pagination),
          admin: User = Depends(require_permission("admin:access", "users:read")), db: Session = Depends(get_db)):
    query = select(User).where(User.deleted_at.is_(None))
    if q:
        like = f"%{q.lower()}%"
        query = query.where(or_(func.lower(User.email).like(like), func.lower(User.username).like(like)))
    if role:
        query = query.where(User.roles.any(Role.name == role))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(User.created_at.desc()).offset(page.offset).limit(page.size)).all()
    scan_counts = dict(db.execute(select(ScanHistory.user_id, func.count()).where(ScanHistory.user_id.in_([u.id for u in rows]))
                                  .group_by(ScanHistory.user_id)).all())
    return {"items": [{**user_out(u, None), "is_active": u.is_active, "last_login_at": u.last_login_at,
                       "scan_count": scan_counts.get(u.id, 0)} for u in rows], "total": total}


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, data: AdminUserPatch, request: Request,
                admin: User = Depends(require_permission("admin:access", "users:write")), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or u.deleted_at:
        raise NotFound("User not found")
    if u.id == admin.id and (data.is_active is False or (data.roles is not None and "admin" not in data.roles)):
        raise AppError("You cannot deactivate yourself or remove your own admin role", code="self_lockout", status_code=400)
    if data.is_active is not None:
        u.is_active = data.is_active
        if not data.is_active:
            revoke_all(db, u.id)
    if data.roles is not None:
        u.roles = list(db.scalars(select(Role).where(Role.name.in_(set(data.roles) | {"user"}))))
    audit(db, "admin.user_update", actor_id=admin.id, target_type="user", target_id=u.id, ip=client_ip(request),
          details=data.model_dump(exclude_unset=True))
    return {**user_out(u, None), "is_active": u.is_active}


# ---------------- scans / models
@router.get("/scans")
def scans(days: int = Query(30, ge=1, le=365), admin: User = Depends(require_permission("admin:access", "analytics:read")),
          db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(select(ScanHistory.recognition_status, ScanHistory.confirmation_status, ScanHistory.processing_status,
                             func.count(), func.avg(ScanHistory.processing_ms), func.avg(ScanHistory.confidence))
                      .where(ScanHistory.created_at >= since)
                      .group_by(ScanHistory.recognition_status, ScanHistory.confirmation_status,
                                ScanHistory.processing_status)).all()
    recent = db.scalars(select(ScanHistory).order_by(ScanHistory.created_at.desc()).limit(25)).all()
    return {"days": days,
            "breakdown": [{"recognition_status": r, "confirmation_status": c, "processing_status": p, "count": n,
                           "avg_ms": round(float(ms), 1) if ms else None, "avg_confidence": round(float(cf), 3) if cf else None}
                          for r, c, p, n, ms, cf in rows],
            "recent": [{"id": s.id, "user_id": s.user_id, "created_at": s.created_at, "recognition_status": s.recognition_status,
                        "confirmation_status": s.confirmation_status, "confidence": s.confidence,
                        "processing_ms": s.processing_ms, "error": s.error,
                        "best_book": s.best_book.title if s.best_book else None} for s in recent]}


@router.get("/models")
def models(admin: User = Depends(require_permission("admin:access")), db: Session = Depends(get_db)):
    registered = db.scalars(select(ModelVersion).order_by(ModelVersion.kind, ModelVersion.created_at.desc())).all()
    return {"active": active_models(), "health": health_check(),
            "registered": [{"id": m.id, "name": m.name, "version": m.version, "kind": m.kind, "is_active": m.is_active,
                            "metrics": m.metrics, "notes": m.notes, "created_at": m.created_at} for m in registered]}


# ---------------- system
@router.get("/system")
def system(admin: User = Depends(require_permission("admin:access")), db: Session = Depends(get_db)):
    s = get_settings()
    db_ok = db.execute(text("SELECT 1")).scalar() == 1
    tables = {}
    for name in sorted(Base.metadata.tables):
        tables[name] = db.execute(text(f'SELECT count(*) FROM "{name}"')).scalar()  # names come from metadata, not input
    size = db.execute(text("SELECT pg_database_size(current_database())")).scalar() if db.get_bind().dialect.name == "postgresql" else None
    redis_status = {"configured": bool(s.redis_url)}
    if s.redis_url:
        try:
            import redis
            redis_status["ok"] = bool(redis.Redis.from_url(s.redis_url, socket_timeout=1).ping())
        except Exception as exc:
            redis_status.update(ok=False, error=type(exc).__name__)
    jobs = db.scalars(select(BackgroundJob).order_by(BackgroundJob.started_at.desc()).limit(20)).all()
    return {"database": {"ok": db_ok, "size_bytes": size, "tables": tables, "pgvector": s.use_pgvector},
            "redis": redis_status, "storage": get_storage().health(), "environment": s.environment,
            "jobs": [{"id": j.id, "name": j.name, "status": j.status, "started_at": j.started_at,
                      "finished_at": j.finished_at, "details": j.details, "error": j.error} for j in jobs]}


@router.get("/api-usage")
def api_usage(hours: int = Query(24, ge=1, le=720), admin: User = Depends(require_permission("admin:access", "analytics:read")),
              db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = db.execute(select(ApiRequestLog.route, ApiRequestLog.method, func.count(), func.avg(ApiRequestLog.latency_ms),
                             func.sum(case((ApiRequestLog.status_code >= 500, 1), else_=0)))
                      .where(ApiRequestLog.created_at >= since).group_by(ApiRequestLog.route, ApiRequestLog.method)
                      .order_by(func.count().desc()).limit(50)).all()
    return {"hours": hours, "routes": [{"route": r, "method": m, "count": c, "avg_ms": round(float(a), 1),
                                        "errors_5xx": int(e or 0)} for r, m, c, a, e in rows]}


@router.get("/audit-logs")
def audit_logs(action: str | None = None, actor_id: uuid.UUID | None = None, page: Page = Depends(pagination),
               admin: User = Depends(require_permission("admin:access")), db: Session = Depends(get_db)):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    if actor_id:
        q = q.where(AuditLog.actor_id == actor_id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(AuditLog.created_at.desc()).offset(page.offset).limit(page.size)).all()
    actors = {u.id: u.username for u in db.scalars(select(User).where(User.id.in_({r.actor_id for r in rows if r.actor_id})))}
    return {"items": [{"id": r.id, "action": r.action, "actor": actors.get(r.actor_id), "actor_id": r.actor_id,
                       "target_type": r.target_type, "target_id": r.target_id, "ip_address": r.ip_address,
                       "details": r.details, "created_at": r.created_at} for r in rows], "total": total}


@router.get("/errors")
def errors(admin: User = Depends(require_permission("admin:access")), db: Session = Depends(get_db)):
    rows = db.scalars(select(ApiRequestLog).where(ApiRequestLog.status_code >= 500)
                      .order_by(ApiRequestLog.created_at.desc()).limit(50)).all()
    failed_jobs = db.scalars(select(BackgroundJob).where(BackgroundJob.status == "failed")
                             .order_by(BackgroundJob.started_at.desc()).limit(20)).all()
    return {"api_errors": [{"route": r.route, "method": r.method, "status_code": r.status_code, "created_at": r.created_at}
                           for r in rows],
            "failed_jobs": [{"name": j.name, "error": j.error, "started_at": j.started_at} for j in failed_jobs]}


# ---------------- moderation
@router.get("/reports")
def reports(status: str = Query("open", pattern="^(open|resolved|dismissed)$"),
            admin: User = Depends(require_permission("moderation")), db: Session = Depends(get_db)):
    rows = db.scalars(select(ContentReport).where(ContentReport.status == status).order_by(ContentReport.created_at.desc())
                      .limit(100)).all()
    out = []
    for r in rows:
        content = None
        if r.target_type == "review":
            rv = db.get(BookReview, uuid.UUID(r.target_id))
            content = {"body": rv.body, "hidden": rv.is_hidden, "book_id": rv.book_id} if rv else None
        out.append({"id": r.id, "target_type": r.target_type, "target_id": r.target_id, "reason": r.reason,
                    "status": r.status, "created_at": r.created_at, "content": content, "note": r.resolution_note})
    return out


@router.post("/reports/{report_id}/resolve")
def resolve(report_id: uuid.UUID, data: ReportResolve, request: Request, admin: User = Depends(require_permission("moderation")),
            db: Session = Depends(get_db)):
    r = db.get(ContentReport, report_id)
    if not r:
        raise NotFound("Report not found")
    r.status, r.resolution_note, r.resolved_by_id = data.status, data.note, admin.id
    r.resolved_at = datetime.now(timezone.utc)
    if data.hide_content and r.target_type == "review":
        rv = db.get(BookReview, uuid.UUID(r.target_id))
        if rv:
            rv.is_hidden, rv.hidden_reason = True, data.note or r.reason
    audit(db, "moderation.resolve", actor_id=admin.id, target_type="report", target_id=r.id, ip=client_ip(request),
          details={"status": data.status, "hide_content": data.hide_content})
    return {"id": r.id, "status": r.status}


# ---------------- platform settings
@router.get("/settings")
def get_settings_(admin: User = Depends(require_permission("admin:access")), db: Session = Depends(get_db)):
    stored = {s.key: s.value for s in db.scalars(select(PlatformSetting))}
    return {k: {"value": stored.get(k), "type": t.__name__} for k, t in EDITABLE_SETTINGS.items()}


@router.put("/settings/{key}")
def put_setting(key: str, data: SettingIn, request: Request, admin: User = Depends(require_permission("settings:write")),
                db: Session = Depends(get_db)):
    if key not in EDITABLE_SETTINGS:
        raise NotFound("Unknown setting")
    typ = EDITABLE_SETTINGS[key]
    if not isinstance(data.value, typ) or (typ is int and isinstance(data.value, bool)):
        raise AppError(f"{key} must be of type {typ.__name__}", code="invalid_setting", status_code=422)
    row = db.get(PlatformSetting, key) or PlatformSetting(key=key)
    row.value, row.updated_by_id = data.value, admin.id
    db.add(row)
    audit(db, "admin.setting_update", actor_id=admin.id, target_type="setting", target_id=key, ip=client_ip(request),
          details={"value": data.value})
    return {"key": key, "value": data.value}
