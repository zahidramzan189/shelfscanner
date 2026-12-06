"""Health checks, public config and access-controlled file serving."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.deps import optional_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import NotFound
from app.models import PlatformSetting, ScanHistory, User
from app.services.storage import get_storage, is_valid_key

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    """Liveness: the process is up."""
    return {"status": "ok"}


@router.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    """Readiness: dependencies reachable."""
    db.execute(text("SELECT 1"))
    storage = get_storage().health()
    return {"status": "ok" if storage.get("ok") else "degraded", "database": "ok", "storage": storage}


@router.get("/config/public")
def public_config(db: Session = Depends(get_db)):
    s = get_settings()
    stored = {p.key: p.value for p in db.scalars(select(PlatformSetting))}
    return {"max_upload_mb": s.max_upload_mb, "registration_open": stored.get("registration_open", True),
            "maintenance_banner": stored.get("maintenance_banner") or None,
            "assistant_enabled": True, "llm_configured": s.llm_provider != "none" and bool(s.llm_api_key or s.llm_base_url)}


@router.get("/files/{key:path}")
def serve_file(key: str, request: Request, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    """Covers and avatars are public; scan images are visible to their owner only."""
    if not is_valid_key(key) or key.startswith("features/"):
        raise NotFound("File not found")
    if key.startswith("scans/"):
        base = key.replace("_thumb", "")
        scan = db.scalar(select(ScanHistory).where(ScanHistory.image_key == base))
        if not user or not scan or scan.user_id != user.id:
            raise NotFound("File not found")
        cache = "private, max-age=300"
    else:
        cache = "public, max-age=86400, immutable"
    data = get_storage().get(key)
    if data is None:
        raise NotFound("File not found")
    media = "image/png" if key.endswith(".png") else "image/webp" if key.endswith(".webp") else "image/jpeg"
    return Response(content=data, media_type=media, headers={"Cache-Control": cache, "X-Content-Type-Options": "nosniff"})
