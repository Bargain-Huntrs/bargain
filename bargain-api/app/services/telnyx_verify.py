"""Telnyx Verify API — server-side SMS one-time-passcode checks.

Replaces Firebase Phone Auth for proving phone ownership: the API starts a
verification (Telnyx texts a code to the number), then checks the code the
user typed. On success the auth router mints a short-lived signed "phone
proof" the client attaches to register / verify-phone — the phone claim is
server-verified end to end instead of trusting a client-minted ID token.

Firebase remains only for FCM push delivery (separate concern).

Config: TELNYX_API_KEY + TELNYX_VERIFY_PROFILE_ID (verify profile created in
Mission Control / API, carries the messaging profile + sender identity).
"""

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

_TELNYX_BASE = "https://api.telnyx.com/v2"


class TelnyxVerifyError(Exception):
    """Upstream Telnyx error with a safe-to-surface message."""

    def __init__(self, detail: str, retryable: bool = False):
        super().__init__(detail)
        self.detail = detail
        self.retryable = retryable


def configured() -> bool:
    return bool(settings.TELNYX_API_KEY and settings.TELNYX_VERIFY_PROFILE_ID)


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.TELNYX_API_KEY}"}


def _first_error(data: dict, fallback: str) -> str:
    try:
        return (data.get("errors") or [{}])[0].get("detail") or fallback
    except AttributeError:
        return fallback


async def send_sms_verification(phone_number: str) -> str:
    """Ask Telnyx to text a verification code to `phone_number` (E.164).

    Returns the verification id on success. Raises TelnyxVerifyError with the
    upstream detail otherwise — the router decides which messages surface.
    """
    if not configured():
        raise TelnyxVerifyError("SMS verification is not configured")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(
                f"{_TELNYX_BASE}/verifications",
                headers=_headers(),
                json={
                    "verify_profile_id": settings.TELNYX_VERIFY_PROFILE_ID,
                    "type": "sms",
                    "phone_number": phone_number,
                },
            )
            data = r.json() if r.content else {}
    except httpx.HTTPError as e:
        raise TelnyxVerifyError(f"verification provider unreachable: {e}", retryable=True)

    if r.status_code >= 400:
        detail = _first_error(data, r.reason_phrase or "unknown error")
        # Rate limits / transient upstream failures are retryable; a rejected
        # destination or bad number is not.
        retryable = r.status_code in (408, 425, 429) or r.status_code >= 500
        raise TelnyxVerifyError(detail, retryable=retryable)
    return (data.get("data") or {}).get("id", "")


async def check_sms_verification(phone_number: str, code: str) -> str:
    """Check a user-entered code against the latest verification for the number.

    Returns "accepted" only when Telnyx confirms the code; otherwise returns
    the upstream status ("rejected", "expired", ...) or raises on transport
    failures so the router can tell a wrong code from a provider outage.
    """
    if not configured():
        raise TelnyxVerifyError("SMS verification is not configured")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(
                f"{_TELNYX_BASE}/verifications/by_phone_number/{phone_number}/actions/verify",
                headers=_headers(),
                json={
                    "code": code,
                    "verify_profile_id": settings.TELNYX_VERIFY_PROFILE_ID,
                },
            )
            data = r.json() if r.content else {}
    except httpx.HTTPError as e:
        raise TelnyxVerifyError(f"verification provider unreachable: {e}", retryable=True)

    if r.status_code >= 400:
        detail = _first_error(data, r.reason_phrase or "unknown error")
        retryable = r.status_code in (408, 425, 429) or r.status_code >= 500
        raise TelnyxVerifyError(detail, retryable=retryable)

    return (data.get("data") or {}).get("response_code") or (data.get("data") or {}).get("status") or "unknown"
