"""Postmaster transport — portfolio central mail engine.

Every send tries the engine first: per-stream monthly budget cap enforced
server-side, suppression list honored, every send metered for HQ
intercompany billing. Direct Resend remains as fallback ONLY when the
engine is unconfigured or unreachable — engine 'suppressed'/'rate_limited'
decisions are authoritative and must not be defeated by the fallback.

Env: POSTMASTER_KEY (x-internal-key shared secret), POSTMASTER_URL
(default https://api.notyced.com/api).
"""

import logging
import os

import httpx

logger = logging.getLogger(__name__)


def try_postmaster(stream: str, to_email: str, subject: str, html_body: str, text_body: str | None = None) -> str:
    """Attempt one engine send. Returns:
    'sent'     — delivered through the engine, caller is done (success)
    'stop'     — engine suppressed/rate-limited: authoritative, do NOT fall back (failure)
    'fallback' — engine unconfigured/unreachable/erroring: caller should use direct transport
    """
    key = (os.environ.get("POSTMASTER_KEY") or "").strip()
    if not key:
        return "fallback"
    base = (os.environ.get("POSTMASTER_URL") or "https://api.notyced.com/api").rstrip("/")
    payload = {"stream": stream, "to": to_email, "subject": subject, "html": html_body}
    if text_body is not None:
        payload["text"] = text_body
    try:
        resp = httpx.post(
            f"{base}/postmaster/send",
            json=payload,
            headers={"x-internal-key": key, "Content-Type": "application/json"},
            timeout=10.0,
        )
        try:
            body = resp.json()
        except Exception:
            body = {}
        if resp.status_code == 200 and body.get("status") == "sent":
            return "sent"
        if body.get("status") in ("suppressed", "rate_limited"):
            logger.warning(f"postmaster {body.get('status')} for {stream} send — honoring engine decision")
            return "stop"
        logger.warning(f"postmaster HTTP {resp.status_code} for {stream} — falling back to direct transport")
        return "fallback"
    except Exception as e:
        logger.warning(f"postmaster error for {stream}: {e} — falling back")
        return "fallback"
