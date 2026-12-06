"""Grounded AI book assistant (retrieval-augmented generation over the catalog).

Retrieval: semantic + keyword search over catalog metadata. Only retrieved
records are given to the LLM, with an instruction to answer from them and say
when information is missing. If no LLM provider is configured, the assistant
runs in an explicit "retrieval-only" mode: it returns the matching catalog
books and says that generation is disabled — it never pretends to be an LLM.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFound, RateLimited
from app.models import Book, ChatConversation, ChatMessage
from app.services.audit import inference_log
from app.services.search import Filters, keyword, semantic

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are ShelfScanner's book discovery assistant.
Answer ONLY using the catalog records provided in <catalog>. Rules:
- Recommend or discuss only books that appear in <catalog>; refer to them by exact title and author.
- Never invent plot details, quotes, ratings, ISBNs or facts not present in the records. If the records do not
  contain what the user asks, say so plainly and suggest what you can do instead.
- You have NOT read the books; you only have catalog metadata and short descriptions. Do not claim otherwise.
- Be concise and helpful. Use short paragraphs or a brief list."""


@dataclass
class Retrieved:
    books: list[Book]

    def context(self) -> str:
        items = []
        for b in self.books:
            items.append({"id": str(b.id), "title": b.title, "authors": [a.name for a in b.authors],
                          "genres": [g.name for g in b.genres], "year": b.publication_year,
                          "description": (b.description or "")[:600], "metadata_source": b.metadata_source})
        return json.dumps(items, ensure_ascii=False)


def retrieve(db: Session, query: str, user_id, k: int = 6) -> Retrieved:
    sem, _ = semantic(db, query, Filters(), 0, k, user_id=user_id, min_score=0.12)
    kw, _ = keyword(db, query, Filters(), "relevance", 0, 3)
    seen, books = set(), []
    for b in [b for b, _ in sem] + kw:
        if b.id not in seen:
            seen.add(b.id)
            books.append(b)
    return Retrieved(books[:k])


def check_quota(db: Session, user_id: uuid.UUID) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=1)
    n = db.scalar(select(func.count(ChatMessage.id)).join(ChatConversation)
                  .where(ChatConversation.user_id == user_id, ChatMessage.role == "user", ChatMessage.created_at >= since))
    from app.services.platform import platform_value
    if n >= platform_value(db, "assistant_daily_message_limit", get_settings().assistant_daily_message_limit):
        raise RateLimited("Daily assistant message limit reached. Try again tomorrow.", details={"retry_after": 3600})


def get_conversation(db: Session, user_id: uuid.UUID, conv_id: uuid.UUID) -> ChatConversation:
    c = db.get(ChatConversation, conv_id)
    if not c or c.user_id != user_id or c.deleted_at:
        raise NotFound("Conversation not found")
    return c


# ---------------------------------------------------------------- providers

def provider_status() -> dict:
    s = get_settings()
    configured = s.llm_provider != "none" and bool(s.llm_api_key or (s.llm_provider == "openai" and s.llm_base_url))
    return {"provider": s.llm_provider, "model": s.llm_model, "configured": configured,
            "mode": "rag" if configured else "retrieval_only"}


def _messages(history: list[ChatMessage], user_msg: str, ctx: str) -> list[dict]:
    msgs = [{"role": m.role, "content": m.content} for m in history[-10:] if m.role in ("user", "assistant")]
    msgs.append({"role": "user", "content": f"<catalog>\n{ctx}\n</catalog>\n\nUser question: {user_msg}"})
    return msgs


def _stream_anthropic(msgs: list[dict]) -> Iterator[str]:
    s = get_settings()
    body = {"model": s.llm_model or "claude-sonnet-4-5", "max_tokens": s.llm_max_tokens, "system": SYSTEM_PROMPT,
            "messages": msgs, "stream": True}
    headers = {"x-api-key": s.llm_api_key or "", "anthropic-version": "2023-06-01", "content-type": "application/json"}
    with httpx.stream("POST", (s.llm_base_url or "https://api.anthropic.com") + "/v1/messages", json=body,
                      headers=headers, timeout=60) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line.startswith("data: "):
                ev = json.loads(line[6:])
                if ev.get("type") == "content_block_delta" and ev["delta"].get("type") == "text_delta":
                    yield ev["delta"]["text"]


def _stream_openai(msgs: list[dict]) -> Iterator[str]:
    s = get_settings()
    body = {"model": s.llm_model or "gpt-4o-mini", "max_tokens": s.llm_max_tokens, "stream": True,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *msgs]}
    headers = {"Authorization": f"Bearer {s.llm_api_key or ''}", "content-type": "application/json"}
    with httpx.stream("POST", (s.llm_base_url or "https://api.openai.com/v1") + "/chat/completions", json=body,
                      headers=headers, timeout=60) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line.startswith("data: ") and line[6:].strip() != "[DONE]":
                delta = json.loads(line[6:])["choices"][0].get("delta", {}).get("content")
                if delta:
                    yield delta


def _retrieval_only(user_msg: str, r: Retrieved) -> Iterator[str]:
    if not r.books:
        yield ("The AI language model is not configured on this server, and I couldn't find catalog books matching "
               "your question. Try different keywords, or ask an administrator to configure an LLM provider.")
        return
    yield ("The AI language model is not configured on this server, so I can't write a conversational answer. "
           "Here are the catalog books that best match your question:\n\n")
    for b in r.books:
        authors = ", ".join(a.name for a in b.authors)
        desc = (b.description or "No description available.").strip()
        yield f"- **{b.title}** by {authors}" + (f" ({b.publication_year})" if b.publication_year else "") + f" — {desc}\n"


def chat_stream(db: Session, user_id: uuid.UUID, message: str, conversation_id: uuid.UUID | None) -> tuple[ChatConversation, Iterator[dict]]:
    """Returns the conversation and a generator of SSE-style events. The assistant message is persisted when
    the generator finishes (also on provider error, with an honest error message)."""
    check_quota(db, user_id)
    conv = get_conversation(db, user_id, conversation_id) if conversation_id else None
    if conv is None:
        conv = ChatConversation(user_id=user_id, title=message.strip()[:80] or "New conversation")
        db.add(conv)
        db.flush()
    history = list(conv.messages)
    db.add(ChatMessage(conversation_id=conv.id, role="user", content=message))
    conv.updated_at = datetime.now(timezone.utc)
    db.flush()
    retrieved = retrieve(db, message, user_id)
    status = provider_status()
    s = get_settings()

    def events() -> Iterator[dict]:
        cited = [str(b.id) for b in retrieved.books]
        yield {"type": "meta", "conversation_id": str(conv.id), "mode": status["mode"],
               "sources": [{"id": str(b.id), "title": b.title, "authors": [a.name for a in b.authors]} for b in retrieved.books]}
        parts: list[str] = []
        provider = s.llm_provider if status["configured"] else "retrieval_only"
        try:
            with inference_log(db, "assistant", f"{provider}:{s.llm_model or ''}", user_id) as info:
                if not status["configured"]:
                    gen = _retrieval_only(message, retrieved)
                elif s.llm_provider == "anthropic":
                    gen = _stream_anthropic(_messages(history, message, retrieved.context()))
                else:
                    gen = _stream_openai(_messages(history, message, retrieved.context()))
                for chunk in gen:
                    parts.append(chunk)
                    yield {"type": "delta", "text": chunk}
                info.update(chars=sum(map(len, parts)), sources=len(cited))
        except Exception as exc:
            log.warning("Assistant provider error: %s", type(exc).__name__)
            msg = "\n\n_The AI provider returned an error, so this answer may be incomplete. Please try again._"
            parts.append(msg)
            yield {"type": "error", "message": "The AI provider is currently unavailable."}
        db.add(ChatMessage(conversation_id=conv.id, role="assistant", content="".join(parts), cited_book_ids=cited,
                           provider=provider, model=s.llm_model if status["configured"] else None))
        db.commit()
        yield {"type": "done"}

    return conv, events()
