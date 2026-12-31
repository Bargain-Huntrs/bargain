"""Direct messages — users can message each other (owner directive 2026-12-31).

The social spine of the marketplace: buyer asks seller about a find, hunters
talk shop, deals get discussed. Design notes:

- Threads are 1:1, optionally anchored to a marketplace item ("about this
  find") — the item context is metadata, not a constraint; the conversation
  is between two people
- Lazy DDL like the rest of the fleet (prod runs no migrations at boot)
- Rate-limited hard: messaging is the #1 spam/off-platform-scam surface on
  every marketplace that has it. Volume limits are the first defense;
  content filtering is a follow-up when abuse patterns are visible
"""
import uuid as uuidlib
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text as sqltext
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import User
from app.routers.auth import get_current_user
from app.core.rate_limit import rate_limit_or_429

import logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/messages", tags=["messages"])


def _ensure_message_tables(db: Session) -> None:
    db.execute(sqltext("""
        CREATE TABLE IF NOT EXISTS dm_threads (
            id UUID PRIMARY KEY,
            user_a UUID NOT NULL REFERENCES users(id),
            user_b UUID NOT NULL REFERENCES users(id),
            item_id VARCHAR(64),
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
            last_message_at TIMESTAMP
        )
    """))
    db.execute(sqltext("""
        CREATE TABLE IF NOT EXISTS dm_messages (
            id UUID PRIMARY KEY,
            thread_id UUID NOT NULL REFERENCES dm_threads(id) ON DELETE CASCADE,
            sender_id UUID NOT NULL REFERENCES users(id),
            body TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
            read_at TIMESTAMP
        )
    """))
    db.execute(sqltext("CREATE INDEX IF NOT EXISTS ix_dm_threads_a ON dm_threads (user_a)"))
    db.execute(sqltext("CREATE INDEX IF NOT EXISTS ix_dm_threads_b ON dm_threads (user_b)"))
    db.execute(sqltext("CREATE INDEX IF NOT EXISTS ix_dm_messages_thread ON dm_messages (thread_id, created_at)"))
    db.commit()



def _notify_new_message(db: Session, thread_id, sender: User, body: str, mid) -> None:
    """Email nudge — exactly once per unread batch. If unread mail from this
    sender already sits in the thread, the recipient was already nudged;
    silence is the anti-spam feature, not a missing one. Never raises."""
    try:
        me = str(sender.id)
        t = db.execute(sqltext("SELECT user_a, user_b FROM dm_threads WHERE id = :tid"), {"tid": thread_id}).mappings().first()
        if not t:
            return
        other = str(t["user_a"]) if str(t["user_b"]) == me else str(t["user_b"])
        prior_unread = db.execute(sqltext("""
            SELECT COUNT(*) AS n FROM dm_messages
            WHERE thread_id = :tid AND sender_id = :sid AND read_at IS NULL AND id != :mid
        """), {"tid": thread_id, "sid": me, "mid": mid}).mappings().first()["n"]
        if prior_unread != 0:
            return
        recipient = db.query(User).filter(User.id == other).first()
        if recipient and recipient.email:
            from app.services import email_service
            sender_name = getattr(sender, "first_name", None) or "A hunter"
            email_service.send_new_message_notice(recipient.email, sender_name, body.strip()[:140])
    except Exception as exc:
        logger.warning("dm notify failed thread=%s: %s", thread_id, exc)


def _pair(a, b):
    """Canonical ordering so a thread between two users is unique regardless
    of who started it."""
    return (str(a), str(b)) if str(a) < str(b) else (str(b), str(a))


class StartThreadIn(BaseModel):
    user_id: str = Field(..., min_length=8, max_length=64)
    item_id: Optional[str] = Field(None, max_length=64)
    body: str = Field(..., min_length=1, max_length=2000)


@router.post("/threads", status_code=status.HTTP_201_CREATED)
async def start_thread(
    payload: StartThreadIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start-or-resume a 1:1 thread with first message attached. Idempotent
    on the user pair — tapping 'message' twice never forks the conversation."""
    rate_limit_or_429("dm-send", f"u:{current_user.id}")
    _ensure_message_tables(db)
    if payload.user_id == str(current_user.id):
        raise HTTPException(status_code=422, detail="Can't message yourself")
    target = db.query(User).filter(User.id == payload.user_id).first()
    if target is None or not target.is_active:
        raise HTTPException(status_code=404, detail="User not found")

    a, b = _pair(current_user.id, payload.user_id)
    row = db.execute(sqltext(
        "SELECT id FROM dm_threads WHERE user_a = :a AND user_b = :b"
    ), {"a": a, "b": b}).first()
    if row:
        thread_id = row[0]
    else:
        thread_id = uuidlib.uuid4()
        db.execute(sqltext("""
            INSERT INTO dm_threads (id, user_a, user_b, item_id, created_at)
            VALUES (:id, :a, :b, :item, NOW())
        """), {"id": thread_id, "a": a, "b": b, "item": payload.item_id})

    mid = uuidlib.uuid4()
    db.execute(sqltext("""
        INSERT INTO dm_messages (id, thread_id, sender_id, body, created_at)
        VALUES (:id, :tid, :sid, :body, NOW())
    """), {"id": mid, "tid": thread_id, "sid": current_user.id, "body": payload.body.strip()[:2000]})
    db.execute(sqltext("UPDATE dm_threads SET last_message_at = NOW() WHERE id = :tid"), {"tid": thread_id})
    db.commit()
    _notify_new_message(db, thread_id, current_user, payload.body, mid)
    return {"ok": True, "threadId": str(thread_id)}


@router.get("/threads")
async def list_threads(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The inbox — newest activity first, with the other party's name, last
    line, and unread count. Cap 100: nobody scrolls deeper in v1."""
    _ensure_message_tables(db)
    me = str(current_user.id)
    rows = db.execute(sqltext("""
        SELECT t.id, t.item_id, t.last_message_at, t.created_at,
               t.user_a, t.user_b,
               (SELECT body FROM dm_messages m WHERE m.thread_id = t.id ORDER BY m.created_at DESC LIMIT 1) AS last_body,
               (SELECT COUNT(*) FROM dm_messages m WHERE m.thread_id = t.id AND m.sender_id != :me AND m.read_at IS NULL) AS unread
        FROM dm_threads t
        WHERE t.user_a = :me OR t.user_b = :me
        ORDER BY COALESCE(t.last_message_at, t.created_at) DESC
        LIMIT 100
    """), {"me": me}).mappings().all()

    other_ids = {str(r["user_b"]) if str(r["user_a"]) == me else str(r["user_a"]) for r in rows}
    names: dict[str, str] = {}
    if other_ids:
        params = {f"u{i}": v for i, v in enumerate(other_ids)}
        in_clause = ", ".join(f":u{i}" for i in range(len(params)))
        for u in db.execute(sqltext(f"SELECT id, email, first_name, last_name FROM users WHERE id IN ({in_clause})"), params).mappings():
            nm = " ".join(x for x in [u.get("first_name"), u.get("last_name")] if x).strip()
            names[str(u["id"])] = nm or (u["email"] or "hunter").split("@")[0]

    out = []
    for r in rows:
        other = str(r["user_b"]) if str(r["user_a"]) == me else str(r["user_a"])
        out.append({
            "threadId": str(r["id"]),
            "otherUserId": other,
            "otherName": names.get(other, "hunter"),
            "itemId": r["item_id"],
            "lastBody": (r["last_body"] or "")[:140],
            "unread": r["unread"],
            "at": (r["last_message_at"] or r["created_at"]).isoformat() if (r["last_message_at"] or r["created_at"]) else None,
        })
    return {"threads": out, "totalUnread": sum(t["unread"] for t in out)}


def _thread_or_404(thread_id: str, me: str, db: Session):
    row = db.execute(sqltext(
        "SELECT id, user_a, user_b, item_id FROM dm_threads WHERE id = :tid"
    ), {"tid": thread_id}).mappings().first()
    if row is None or (str(row["user_a"]) != me and str(row["user_b"]) != me):
        raise HTTPException(status_code=404, detail="Thread not found")
    return row


@router.get("/threads/{thread_id}")
async def read_thread(
    thread_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Full thread, oldest first; reading marks the other party's messages read."""
    _ensure_message_tables(db)
    me = str(current_user.id)
    t = _thread_or_404(thread_id, me, db)
    rows = db.execute(sqltext("""
        SELECT id, sender_id, body, created_at, read_at FROM dm_messages
        WHERE thread_id = :tid ORDER BY created_at ASC LIMIT 500
    """), {"tid": thread_id}).mappings().all()
    db.execute(sqltext(
        "UPDATE dm_messages SET read_at = NOW() WHERE thread_id = :tid AND sender_id != :me AND read_at IS NULL"
    ), {"tid": thread_id, "me": me})
    db.commit()
    other = str(t["user_b"]) if str(t["user_a"]) == me else str(t["user_a"])
    return {
        "threadId": thread_id,
        "otherUserId": other,
        "itemId": t["item_id"],
        "messages": [{
            "id": str(r["id"]),
            "mine": str(r["sender_id"]) == me,
            "body": r["body"],
            "at": r["created_at"].isoformat() if r["created_at"] else None,
            "read": r["read_at"] is not None,
        } for r in rows],
    }


class SendIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=2000)


@router.post("/threads/{thread_id}", status_code=status.HTTP_201_CREATED)
async def send_message(
    thread_id: str,
    payload: SendIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("dm-send", f"u:{current_user.id}")
    _ensure_message_tables(db)
    me = str(current_user.id)
    _thread_or_404(thread_id, me, db)
    mid = uuidlib.uuid4()
    db.execute(sqltext("""
        INSERT INTO dm_messages (id, thread_id, sender_id, body, created_at)
        VALUES (:id, :tid, :sid, :body, NOW())
    """), {"id": mid, "tid": thread_id, "sid": current_user.id, "body": payload.body.strip()[:2000]})
    db.execute(sqltext("UPDATE dm_threads SET last_message_at = NOW() WHERE id = :tid"), {"tid": thread_id})
    db.commit()
    _notify_new_message(db, thread_id, current_user, payload.body, mid)
    return {"ok": True, "id": str(mid)}
