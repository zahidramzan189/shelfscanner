from __future__ import annotations

import time
import uuid
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.models import AuditLog, ModelInferenceLog


def audit(db: Session, action: str, *, actor_id: uuid.UUID | None = None, target_type: str | None = None,
          target_id: object = None, ip: str | None = None, details: dict | None = None) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type,
                    target_id=str(target_id) if target_id is not None else None, ip_address=ip, details=details))


@contextmanager
def inference_log(db: Session, kind: str, model: str | None, user_id: uuid.UUID | None):
    """Records latency/success of every model inference for admin monitoring."""
    t0 = time.perf_counter()
    info: dict = {}
    ok = True
    try:
        yield info
    except Exception:
        ok = False
        raise
    finally:
        db.add(ModelInferenceLog(kind=kind, model=info.pop("model", model), user_id=user_id, success=ok,
                                 latency_ms=round((time.perf_counter() - t0) * 1000, 2), details=info or None))
