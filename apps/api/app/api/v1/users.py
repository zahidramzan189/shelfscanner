from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai.preprocessing.image_ops import ImageValidationError, decode_and_validate, resize_max, to_jpeg_bytes
from app.api.deps import current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models import Notification, ScanHistory, User, UserBook, UserFavorite, UserPreferences
from app.schemas.common import PreferencesUpdate, ProfileUpdate
from app.services import recommendations as rec_svc
from app.services.analytics import user_stats
from app.services.presenters import book_card, user_out
from app.services.storage import get_storage, new_key

router = APIRouter(prefix="/users", tags=["users"])


def _prefs(db: Session, user: User) -> UserPreferences:
    p = db.get(UserPreferences, user.id)
    if p is None:
        p = UserPreferences(user_id=user.id)
        db.add(p)
        db.flush()
    return p


def prefs_out(p: UserPreferences) -> dict:
    return {"favorite_genres": p.favorite_genres or [], "favorite_authors": p.favorite_authors or [],
            "reading_interests": p.reading_interests or [], "preferred_languages": p.preferred_languages or [],
            "yearly_goal": p.yearly_goal, "onboarding_completed": p.onboarding_completed}


@router.get("/me")
def get_me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(user, db.get(UserPreferences, user.id))


@router.patch("/me")
def update_me(data: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(user.profile, field, value)
    return user_out(user, db.get(UserPreferences, user.id))


@router.post("/me/avatar")
async def upload_avatar(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = await file.read(2 * 1024 * 1024 + 1)
    try:
        img = decode_and_validate(data, max_bytes=2 * 1024 * 1024).bgr
    except ImageValidationError as exc:
        raise AppError(str(exc), code="invalid_image", status_code=422) from exc
    key = new_key("avatars", "jpg")
    get_storage().put(key, to_jpeg_bytes(resize_max(img, 256)), "image/jpeg")
    if user.profile.avatar_key:
        get_storage().delete(user.profile.avatar_key)
    user.profile.avatar_key = key
    return user_out(user, db.get(UserPreferences, user.id))


@router.get("/me/preferences")
def get_preferences(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return prefs_out(_prefs(db, user))


@router.patch("/me/preferences")
def update_preferences(data: PreferencesUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _prefs(db, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(p, field, value)
    if data.yearly_goal:
        from app.services.reading import set_goal
        from app.services.analytics import today
        set_goal(db, user.id, today().year, None, data.yearly_goal)
    db.flush()
    rec_svc.generate(db, user.id)  # preferences change the cold-start profile immediately
    return prefs_out(p)


@router.get("/me/stats")
def stats(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_stats(db, user.id)


@router.get("/me/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything the dashboard needs in one round-trip; every number comes from the database."""
    reading = db.scalars(select(UserBook).where(UserBook.user_id == user.id, UserBook.status == "reading")
                         .order_by(UserBook.updated_at.desc()).limit(6)).all()
    completed = db.scalars(select(UserBook).where(UserBook.user_id == user.id, UserBook.status == "completed")
                           .order_by(UserBook.finished_at.desc().nulls_last()).limit(6)).all()
    scans = db.scalars(select(ScanHistory).where(ScanHistory.user_id == user.id, ScanHistory.deleted_at.is_(None))
                       .order_by(ScanHistory.created_at.desc()).limit(6)).all()
    favs = db.scalars(select(UserFavorite).where(UserFavorite.user_id == user.id)
                      .order_by(UserFavorite.created_at.desc()).limit(6)).all()
    notes = db.scalars(select(Notification).where(Notification.user_id == user.id)
                       .order_by(Notification.created_at.desc()).limit(5)).all()
    recs = rec_svc.get_cached(db, user.id, k=8)
    from app.services.presenters import file_url
    return {
        "user": user_out(user, db.get(UserPreferences, user.id)),
        "stats": user_stats(db, user.id),
        "currently_reading": [{"book": book_card(u.book), "progress_percent": u.progress_percent, "current_page": u.current_page,
                               "page_count": u.book.page_count} for u in reading],
        "recently_completed": [{"book": book_card(u.book), "finished_at": u.finished_at} for u in completed],
        "recent_scans": [{"id": s.id, "created_at": s.created_at, "recognition_status": s.recognition_status,
                          "confirmation_status": s.confirmation_status, "thumbnail_url": file_url(s.thumb_key),
                          "book": book_card(s.confirmed_book or s.best_book) if (s.confirmed_book or s.best_book) else None}
                         for s in scans],
        "favorites": [book_card(f.book) for f in favs],
        "recommendations": [{"book": book_card(r.book), "score": round(r.score, 4), "reasons": r.reasons} for r in recs],
        "notifications": [{"id": n.id, "title": n.title, "body": n.body, "link": n.link, "type": n.type,
                           "read": n.read_at is not None, "created_at": n.created_at} for n in notes],
        "max_upload_mb": get_settings().max_upload_mb,
    }
