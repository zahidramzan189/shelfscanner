from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models import Notification, NotificationPreferences

_PREF_FOR_TYPE = {"reading_reminder": "inapp_reading_reminders", "feature": "inapp_product_updates",
                  "goal": "inapp_reading_reminders"}


def notify(db: Session, user_id: uuid.UUID, type_: str, title: str, body: str, link: str | None = None) -> Notification | None:
    """Create an in-app notification, honouring the user's preferences for optional types.
    Security and account notifications are always delivered."""
    pref_field = _PREF_FOR_TYPE.get(type_)
    if pref_field:
        prefs = db.get(NotificationPreferences, user_id)
        if prefs is not None and not getattr(prefs, pref_field):
            return None
    n = Notification(user_id=user_id, type=type_, title=title, body=body, link=link)
    db.add(n)
    return n
