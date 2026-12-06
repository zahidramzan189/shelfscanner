from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import Page, current_user, pagination
from app.core.database import get_db
from app.core.errors import NotFound
from app.models import Notification, NotificationPreferences, User
from app.schemas.common import NotificationPrefsUpdate

router = APIRouter(prefix="/notifications", tags=["notifications"])


def out(n: Notification) -> dict:
    return {"id": n.id, "type": n.type, "title": n.title, "body": n.body, "link": n.link,
            "read": n.read_at is not None, "created_at": n.created_at}


@router.get("")
def list_notifications(unread_only: bool = False, page: Page = Depends(pagination), user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.read_at.is_(None))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id,
                                                                            Notification.read_at.is_(None)))
    rows = db.scalars(q.order_by(Notification.created_at.desc()).offset(page.offset).limit(page.size)).all()
    return {"items": [out(n) for n in rows], "total": total, "unread": unread}


@router.get("/unread-count")
def unread_count(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"unread": db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)))}


@router.patch("/{notification_id}/read")
def mark_read(notification_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise NotFound("Notification not found")
    n.read_at = n.read_at or datetime.now(timezone.utc)
    return out(n)


@router.post("/read-all")
def mark_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
               .values(read_at=datetime.now(timezone.utc)))
    return {"unread": 0}


@router.delete("/{notification_id}", status_code=204)
def delete(notification_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise NotFound("Notification not found")
    db.delete(n)


def _prefs(db: Session, user: User) -> NotificationPreferences:
    p = db.get(NotificationPreferences, user.id)
    if not p:
        p = NotificationPreferences(user_id=user.id)
        db.add(p)
        db.flush()
    return p


def prefs_out(p: NotificationPreferences) -> dict:
    return {"email_security": p.email_security, "email_reading_reminders": p.email_reading_reminders,
            "inapp_reading_reminders": p.inapp_reading_reminders, "inapp_product_updates": p.inapp_product_updates}


@router.get("/preferences")
def get_prefs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return prefs_out(_prefs(db, user))


@router.patch("/preferences")
def set_prefs(data: NotificationPrefsUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _prefs(db, user)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(p, k, v)
    return prefs_out(p)
