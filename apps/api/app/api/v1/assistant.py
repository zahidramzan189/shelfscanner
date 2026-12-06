from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import pagination, Page, verified_user
from app.core.database import SessionLocal, get_db
from app.models import Book, ChatConversation, User
from app.schemas.common import ChatIn
from app.services import assistant as svc
from app.services.presenters import book_card

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.get("/status")
def status(user: User = Depends(verified_user)):
    return svc.provider_status()


@router.post("/chat")
def chat(data: ChatIn, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    """Non-streaming variant: runs the same pipeline and returns the whole answer."""
    conv, events = svc.chat_stream(db, user.id, data.message, data.conversation_id)
    text, meta, error = [], {}, None
    for ev in events:
        if ev["type"] == "delta":
            text.append(ev["text"])
        elif ev["type"] == "meta":
            meta = ev
        elif ev["type"] == "error":
            error = ev["message"]
    return {"conversation_id": conv.id, "mode": meta.get("mode"), "sources": meta.get("sources", []),
            "answer": "".join(text), "error": error}


@router.post("/chat/stream")
def chat_stream(data: ChatIn, user: User = Depends(verified_user)):
    """Server-sent events: meta → delta* → done. Uses its own DB session that lives as long as the stream."""
    db = SessionLocal()
    try:
        _, events = svc.chat_stream(db, user.id, data.message, data.conversation_id)
    except Exception:
        db.rollback()
        db.close()
        raise

    def gen():
        try:
            for ev in events:
                yield f"data: {json.dumps(ev)}\n\n"
        except Exception:
            db.rollback()
            yield f"data: {json.dumps({'type': 'error', 'message': 'Stream interrupted'})}\n\n"
        finally:
            db.close()

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations")
def conversations(page: Page = Depends(pagination), user: User = Depends(verified_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ChatConversation).where(ChatConversation.user_id == user.id, ChatConversation.deleted_at.is_(None))
                      .order_by(ChatConversation.updated_at.desc()).offset(page.offset).limit(page.size)).all()
    return [{"id": c.id, "title": c.title, "updated_at": c.updated_at, "message_count": len(c.messages)} for c in rows]


@router.get("/conversations/{conv_id}")
def conversation(conv_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    c = svc.get_conversation(db, user.id, conv_id)
    ids = {uuid.UUID(i) for m in c.messages for i in (m.cited_book_ids or [])}
    books = {str(b.id): b for b in db.scalars(select(Book).where(Book.id.in_(ids)))} if ids else {}
    return {"id": c.id, "title": c.title, "messages": [
        {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at, "provider": m.provider,
         "sources": [book_card(books[i]) for i in (m.cited_book_ids or []) if i in books]} for m in c.messages]}


@router.delete("/conversations/{conv_id}", status_code=204)
def delete_conversation(conv_id: uuid.UUID, user: User = Depends(verified_user), db: Session = Depends(get_db)):
    svc.get_conversation(db, user.id, conv_id).deleted_at = datetime.now(timezone.utc)
