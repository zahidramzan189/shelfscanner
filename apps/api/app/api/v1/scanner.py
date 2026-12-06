from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import Page, limit, pagination, verified_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models import Book, ScanHistory, User
from app.schemas.common import ConfirmIn, RecognizeIn
from app.services import recommendations as rec_svc
from app.services import scanner as svc

router = APIRouter(prefix="/scanner", tags=["scanner"])


@router.post("/upload", status_code=201, dependencies=[Depends(limit("scan", "rate_limit_scan", by_user=True))])
async def upload(file: UploadFile = File(...), user: User = Depends(verified_user), db: Session = Depends(get_db)):
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)  # never read more than the limit into memory
    scan = svc.upload(db, user, data, file.content_type)
    return svc.scan_out(scan)


@router.post("/recognize")
def recognize(data: RecognizeIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    scan = svc.get_owned(db, user, data.scan_id)
    svc.run_recognition(db, user, scan)
    db.flush()
    db.refresh(scan)
    return svc.scan_out(scan)


@router.get("/history")
def history(q: str = "", status: str | None = Query(None, pattern="^(confident|possible|uncertain|failed)$"),
            confirmation: str | None = Query(None, pattern="^(pending|confirmed|corrected|rejected)$"),
            page: Page = Depends(pagination), user: User = Depends(verified_user), db: Session = Depends(get_db)):
    query = select(ScanHistory).where(ScanHistory.user_id == user.id, ScanHistory.deleted_at.is_(None))
    if status == "failed":
        query = query.where(ScanHistory.processing_status == "failed")
    elif status:
        query = query.where(ScanHistory.recognition_status == status)
    if confirmation:
        query = query.where(ScanHistory.confirmation_status == confirmation)
    if q.strip():
        like = f"%{q.strip()}%"
        book_ids = select(Book.id).where(Book.title.ilike(like))
        query = query.where(or_(ScanHistory.ocr_text.ilike(like), ScanHistory.best_book_id.in_(book_ids),
                                ScanHistory.confirmed_book_id.in_(book_ids)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(ScanHistory.created_at.desc()).offset(page.offset).limit(page.size)).unique().all()
    return {"items": [svc.scan_out(s) for s in rows], "total": total, "page": page.page, "size": page.size}


@router.get("/history/{scan_id}")
def get_scan(scan_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    return svc.scan_out(svc.get_owned(db, user, scan_id))


@router.post("/history/{scan_id}/confirm")
def confirm(scan_id: uuid.UUID, data: ConfirmIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    scan = svc.confirm(db, user, svc.get_owned(db, user, scan_id), data.book_id, data.add_to_library, data.status)
    rec_svc.invalidate()
    db.flush()
    db.refresh(scan)  # load confirmed_book for the response
    return svc.scan_out(scan)


@router.post("/history/{scan_id}/reject")
def reject(scan_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    scan = svc.reject(svc.get_owned(db, user, scan_id))
    db.flush()
    db.refresh(scan)
    return svc.scan_out(scan)


@router.post("/history/{scan_id}/rescan")
def rescan(scan_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    scan = svc.run_recognition(db, user, svc.get_owned(db, user, scan_id))
    db.flush()
    db.refresh(scan)
    return svc.scan_out(scan)


@router.delete("/history/{scan_id}", status_code=204)
def delete_scan(scan_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    svc.delete_scan(db, svc.get_owned(db, user, scan_id))


@router.delete("/history", status_code=204)
def clear_history(user: User = Depends(verified_user), db: Session = Depends(get_db)):
    for s in db.scalars(select(ScanHistory).where(ScanHistory.user_id == user.id, ScanHistory.deleted_at.is_(None))):
        svc.delete_scan(db, s)
