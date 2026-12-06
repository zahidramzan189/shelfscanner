"""Runtime-editable platform settings (admin UI) with environment defaults."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import PlatformSetting


def platform_value(db: Session, key: str, default):
    row = db.get(PlatformSetting, key)
    return default if row is None or row.value is None else row.value
