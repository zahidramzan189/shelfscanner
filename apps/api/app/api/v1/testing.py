"""Test-environment helpers for end-to-end tests. Mounted ONLY when ENVIRONMENT=test
(see app/main.py); production startup refuses non-SMTP email backends anyway."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.errors import NotFound
from app.services import email as mail

router = APIRouter(prefix="/_test", tags=["testing"], include_in_schema=False)


@router.get("/last-email")
def last_email(to: str = Query(...)):
    for m in reversed(mail.OUTBOX):
        if m.to.lower() == to.lower():
            return {"to": m.to, "subject": m.subject, "text": m.text}
    raise NotFound("No email for that address")
