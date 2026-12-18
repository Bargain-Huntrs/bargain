"""Contact form endpoint — emails submissions to the team inbox."""
import html
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi import Depends

from app.core.rate_limit import rate_limit_or_429, request_ip
from app.db.session import get_db
from app.services.email_service import _send_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/contact", tags=["contact"])


def _subject_line(value: str, limit: int = 120) -> str:
    """Collapse user-controlled whitespace before it enters an email subject."""
    return " ".join((value or "").split())[:limit] or "Message"

CONTACT_INBOX = "hello@bargainhuntrs.com"

TOPICS = ["general", "support", "partnership", "seller", "press", "other"]


class ContactRequest(BaseModel):
    name: str
    email: EmailStr
    topic: str = "general"
    message: str
    website: Optional[str] = None  # honeypot — must stay empty

    @field_validator("name", "message")
    @classmethod
    def not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()

    @field_validator("message")
    @classmethod
    def message_length(cls, v):
        if len(v) > 5000:
            raise ValueError("Message too long")
        return v

    @field_validator("topic")
    @classmethod
    def valid_topic(cls, v):
        return v if v in TOPICS else "general"


_contact_table_ensured = False


def _ensure_contact_table(db: Session) -> None:
    """Lazy contact-submission ledger — mirrors the feedback table pattern.

    Email forwarding is best-effort infrastructure; the durable row ensures a
    customer message is not silently lost when the outbound provider is down.
    """
    global _contact_table_ensured
    if _contact_table_ensured:
        return
    try:
        db.execute(text(
            """CREATE TABLE IF NOT EXISTS contact_submissions (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                name VARCHAR(200) NOT NULL,
                email VARCHAR(255) NOT NULL,
                topic VARCHAR(40) NOT NULL DEFAULT 'general',
                message TEXT NOT NULL,
                ip VARCHAR(64),
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )"""
        ))
        db.commit()
    except Exception:
        db.rollback()
    _contact_table_ensured = True


class ContactResponse(BaseModel):
    success: bool
    message: str


@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def submit_contact(body: ContactRequest, request: Request, db: Session = Depends(get_db)):
    """Persist and forward a contact-form submission to the team inbox."""
    if body.website:
        # Honeypot tripped — pretend it worked, send nothing.
        return ContactResponse(success=True, message="Your message has been sent.")
    rate_limit_or_429("contact-form", request_ip(request))

    persisted = False
    try:
        _ensure_contact_table(db)
        db.execute(
            text(
                "INSERT INTO contact_submissions (name, email, topic, message, ip) "
                "VALUES (:name, :email, :topic, :message, :ip)"
            ),
            {
                "name": body.name,
                "email": str(body.email),
                "topic": body.topic,
                "message": body.message,
                "ip": request_ip(request),
            },
        )
        db.commit()
        persisted = True
    except Exception as e:
        db.rollback()
        logger.warning(f"contact persist failed (email still attempted): {e}")

    esc = html.escape
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="margin-bottom: 4px;">New contact form submission</h2>
        <p style="color: #666; margin-top: 0;">Topic: <strong>{esc(body.topic)}</strong></p>
        <table style="border-collapse: collapse; margin: 16px 0;">
            <tr><td style="padding: 4px 12px 4px 0; color: #666;">Name</td><td><strong>{esc(body.name)}</strong></td></tr>
            <tr><td style="padding: 4px 12px 4px 0; color: #666;">Email</td><td><a href="mailto:{esc(body.email)}">{esc(body.email)}</a></td></tr>
        </table>
        <div style="background: #f4f4f5; border-radius: 8px; padding: 16px; white-space: pre-wrap;">{esc(body.message)}</div>
    </div>
    """
    sent = _send_email(CONTACT_INBOX, f"[Contact] {body.topic}: {_subject_line(body.name)}", html_body)
    if not sent:
        logger.warning(f"Contact form email not delivered (no RESEND key or send failure) — from {body.email}, topic {body.topic}")
    if not sent and not persisted:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Contact delivery is temporarily unavailable. Please email hello@bargainhuntrs.com directly.",
        )
    return ContactResponse(success=True, message="Your message has been sent.")


# --- Homepage feedback form -------------------------------------------------
#
# Owner directive: every project homepage carries a feedback form; submissions
# arrive by email at the project gmail. Name/email are optional so a drive-by
# visitor can still report a missed deal. Honeypot field ("website") — real
# users never see it, bots fill it; we fake-accept those to waste their time
# without sending mail.

FEEDBACK_INBOX = "bargain4huntrs@gmail.com"

_feedback_table_ensured = False


def _ensure_feedback_table(db: Session) -> None:
    """Lazy DDL — same self-healing pattern as newsletter/crm (prod runs no
    migrations at boot)."""
    global _feedback_table_ensured
    if _feedback_table_ensured:
        return
    try:
        db.execute(text(
            """CREATE TABLE IF NOT EXISTS feedback_submissions (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                name VARCHAR(120),
                email VARCHAR(255),
                message TEXT NOT NULL,
                ip VARCHAR(64),
                created_at TIMESTAMP NOT NULL DEFAULT NOW()
            )"""
        ))
        db.commit()
    except Exception:
        db.rollback()
    _feedback_table_ensured = True


class FeedbackRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    message: str
    website: Optional[str] = None  # honeypot — must stay empty

    @field_validator("message")
    @classmethod
    def message_valid(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Message cannot be empty")
        if len(v) > 5000:
            raise ValueError("Message too long (5000 chars max)")
        return v

    @field_validator("name")
    @classmethod
    def name_len(cls, v):
        if v and len(v.strip()) > 120:
            raise ValueError("Name too long")
        return (v or "").strip() or None

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        v = (v or "").strip()
        if not v:
            return None
        if len(v) > 255 or "@" not in v:
            raise ValueError("Invalid email")
        return v


class FeedbackResponse(BaseModel):
    success: bool
    message: str


@router.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(body: FeedbackRequest, request: Request, db: Session = Depends(get_db)):
    """Homepage feedback — persists the submission and emails it to the project inbox."""
    if body.website:
        # honeypot tripped — pretend it worked, send nothing
        return FeedbackResponse(success=True, message="Thanks for your feedback!")
    rate_limit_or_429("feedback-form", request_ip(request))

    ip = request_ip(request)
    try:
        _ensure_feedback_table(db)
        db.execute(
            text(
                "INSERT INTO feedback_submissions (name, email, message, ip) "
                "VALUES (:name, :email, :message, :ip)"
            ),
            {"name": body.name, "email": body.email, "message": body.message, "ip": ip},
        )
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"feedback persist failed (email still attempted): {e}")

    esc = html.escape
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
        <h2 style="margin-bottom: 4px;">Homepage feedback — BargainHuntrs</h2>
        <table style="border-collapse: collapse; margin: 16px 0;">
            <tr><td style="padding: 4px 12px 4px 0; color: #666;">Name</td><td><strong>{esc(body.name or '—')}</strong></td></tr>
            <tr><td style="padding: 4px 12px 4px 0; color: #666;">Email</td><td>{esc(body.email or '—')}</td></tr>
        </table>
        <div style="background: #f4f4f5; border-radius: 8px; padding: 16px; white-space: pre-wrap;">{esc(body.message)}</div>
    </div>
    """
    subject = f"[Bargain Feedback] {_subject_line(body.message, 40)}"
    sent = _send_email(FEEDBACK_INBOX, subject, html_body)
    if not sent:
        logger.warning(f"Feedback email not delivered (no RESEND key or send failure) — message: {body.message[:80]}")
    return FeedbackResponse(success=True, message="Thanks for your feedback!")
