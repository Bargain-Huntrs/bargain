"""
Notification API Router

Endpoints for viewing notification history and testing channels.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
import base64
import time
from uuid import UUID
from datetime import datetime
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from app.db.session import get_db
from app.db.models import User, NotificationLog, ArbitrageDeal, PushDeviceToken
from app.routers.auth import get_current_user
from app.services.notification_service import distribute_deal, DealInfo, send_plain_sms
from app.services.niche_service import get_all_niches, get_niche
from app.core.config import settings

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

TELNYX_STOP_KEYWORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
TELNYX_START_KEYWORDS = {"START", "YES", "UNSTOP"}
TELNYX_HELP_KEYWORDS = {"HELP", "INFO"}


class NotificationResponse(BaseModel):
    id: str
    asin: Optional[str] = None
    channel: str
    recipient: Optional[str] = None
    status: str
    error: Optional[str] = None
    sent_at: Optional[str] = None
    created_at: str


class ChannelStatus(BaseModel):
    channel: str
    configured: bool


class TestNotificationResponse(BaseModel):
    results: dict


@router.get("/channels", response_model=List[ChannelStatus])
async def list_channels(
    current_user: User = Depends(get_current_user),
):
    """List all notification channels and their configuration status."""
    channels = [
        ("discord", bool(settings.DISCORD_WEBHOOK_URL)),
        ("telegram", bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHANNEL_ID)),
        ("twitter", bool(settings.TWITTER_API_KEY and settings.TWITTER_ACCESS_TOKEN)),
        ("facebook", bool(settings.FACEBOOK_PAGE_ACCESS_TOKEN and settings.FACEBOOK_PAGE_ID)),
        ("push", bool(settings.FIREBASE_PROJECT_ID and settings.FIREBASE_CLIENT_EMAIL)),
        ("email", bool(settings.RESEND_API_KEY)),
        ("sms", bool(settings.TELNYX_API_KEY and settings.TELNYX_FROM_NUMBER)),
    ]
    return [ChannelStatus(channel=name, configured=configured) for name, configured in channels]


@router.get("/history", response_model=List[NotificationResponse])
async def notification_history(
    channel: Optional[str] = Query(None, description="Filter by channel"),
    status: Optional[str] = Query(None, description="Filter by status (sent, failed)"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """View notification send history. Non-admin users see only their own notifications."""
    query = db.query(NotificationLog)

    # Non-admin users only see their own notifications (filtered by recipient)
    is_admin = getattr(current_user, "is_admin", False)
    if not is_admin:
        # Filter to notifications sent to this user's email or FCM token
        user_email = current_user.email or ""
        query = query.filter(NotificationLog.recipient == user_email)

    if channel:
        query = query.filter(NotificationLog.channel == channel)
    if status:
        query = query.filter(NotificationLog.status == status)

    query = query.order_by(NotificationLog.created_at.desc())
    logs = query.offset(offset).limit(limit).all()

    return [
        NotificationResponse(
            id=str(log.id),
            asin=log.asin,
            channel=log.channel,
            # Redact recipient for non-admin users
            recipient=log.recipient if is_admin else "***",
            status=log.status,
            error=log.error,
            sent_at=log.sent_at.isoformat() if log.sent_at else None,
            created_at=log.created_at.isoformat() if log.created_at else "",
        )
        for log in logs
    ]


@router.post("/test", response_model=TestNotificationResponse)
async def test_notification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a test notification to all configured channels. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required to send test notifications.")
    test_deal = DealInfo(
        asin="TEST001",
        title="Test Deal — Notification System Check",
        buy_price=__import__("decimal").Decimal("19.99"),
        sell_price=__import__("decimal").Decimal("39.99"),
        net_profit=__import__("decimal").Decimal("12.50"),
        roi=__import__("decimal").Decimal("0.63"),
        deal_tier="arbitrage",
        buy_url="https://www.amazon.com/dp/B08N5WRWNW",
        image_url=None,
    )

    results = await distribute_deal(test_deal, db)
    return TestNotificationResponse(results=results)


@router.post("/deal/{deal_id}/distribute", response_model=TestNotificationResponse)
async def distribute_existing_deal(
    deal_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Manually distribute an existing arbitrage deal to all notification channels. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required to distribute deals.")
    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    deal_info = DealInfo.from_deal(deal)
    results = await distribute_deal(deal_info, db)
    return TestNotificationResponse(results=results)


# ─── Notification Preferences ───────────────────────────────────────────────

class NotificationPreferencesResponse(BaseModel):
    email_deal_alerts: bool
    sms_deal_alerts: bool
    discord_alerts: bool
    telegram_alerts: bool
    push_notifications: bool
    weekly_digest: bool
    glitch_alerts: bool
    alert_max_per_day: int = 0
    quiet_start_hour: Optional[int] = None
    quiet_end_hour: Optional[int] = None
    alert_timezone: Optional[str] = None


class NotificationPreferencesUpdate(BaseModel):
    email_deal_alerts: Optional[bool] = None
    sms_deal_alerts: Optional[bool] = None
    discord_alerts: Optional[bool] = None
    telegram_alerts: Optional[bool] = None
    push_notifications: Optional[bool] = None
    weekly_digest: Optional[bool] = None
    glitch_alerts: Optional[bool] = None
    alert_max_per_day: Optional[int] = None
    quiet_start_hour: Optional[int] = None
    quiet_end_hour: Optional[int] = None
    alert_timezone: Optional[str] = None


def _prefs_response(current_user: User) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        email_deal_alerts=bool(current_user.email_deal_alerts),
        sms_deal_alerts=bool(current_user.sms_deal_alerts),
        discord_alerts=bool(current_user.discord_alerts),
        telegram_alerts=bool(current_user.telegram_alerts),
        push_notifications=bool(current_user.push_notifications),
        weekly_digest=bool(current_user.weekly_digest),
        glitch_alerts=bool(current_user.glitch_alerts),
        alert_max_per_day=int(current_user.alert_max_per_day or 0),
        quiet_start_hour=current_user.quiet_start_hour,
        quiet_end_hour=current_user.quiet_end_hour,
        alert_timezone=current_user.alert_timezone,
    )


@router.get("/preferences", response_model=NotificationPreferencesResponse)
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
):
    """Return the current user's notification preferences."""
    return _prefs_response(current_user)


@router.put("/preferences", response_model=NotificationPreferencesResponse)
async def update_notification_preferences(
    body: NotificationPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the current user's notification preferences.

    SMS deal alerts require a Hunter subscription.
    """
    is_paid = (current_user.subscription_tier or "").lower() in ("hunter", "pro", "agency")

    # SMS alerts are restricted to paid tiers and must be backed by a real
    # Telnyx configuration. Never let a user opt into a channel that cannot
    # deliver.
    if body.sms_deal_alerts is True:
        if not (settings.TELNYX_API_KEY and settings.TELNYX_FROM_NUMBER):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="SMS deal alerts are not currently available.",
            )
        if not is_paid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="SMS deal alerts require a paid subscription.",
            )
        if not (current_user.phone_number and getattr(current_user, "phone_verified", False)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verify a mobile number before enabling SMS deal alerts.",
            )

    # Validate the new limit fields before touching the user row.
    if body.alert_max_per_day is not None and not (0 <= body.alert_max_per_day <= 500):
        raise HTTPException(status_code=400, detail="alert_max_per_day must be 0 (unlimited) – 500")
    for h in (body.quiet_start_hour, body.quiet_end_hour):
        if h is not None and not (0 <= h <= 23):
            raise HTTPException(status_code=400, detail="quiet hours must be 0–23")
    if body.alert_timezone is not None:
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(body.alert_timezone)
        except Exception:
            raise HTTPException(status_code=400, detail="alert_timezone must be an IANA name like America/Chicago")

    updates = body.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return _prefs_response(current_user)


def _verify_telnyx_signature(payload: bytes, timestamp: Optional[str], signature: Optional[str]) -> bool:
    if not (settings.TELNYX_PUBLIC_KEY and timestamp and signature):
        return False
    try:
        if abs(time.time() - int(timestamp)) > 300:
            return False
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(settings.TELNYX_PUBLIC_KEY))
        public_key.verify(base64.b64decode(signature), timestamp.encode() + b"|" + payload)
        return True
    except Exception:
        return False


def _inbound_message_parts(event: dict) -> tuple[str, str]:
    payload = (event.get("data") or {}).get("payload") or {}
    from_info = payload.get("from") or {}
    phone = from_info.get("phone_number") or payload.get("from_phone_number") or ""
    text = payload.get("text") or ""
    return phone.strip(), text.strip()


@router.post("/telnyx/webhook")
async def telnyx_inbound_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    timestamp = request.headers.get("telnyx-timestamp")
    signature = request.headers.get("telnyx-signature-ed25519")
    if not _verify_telnyx_signature(payload, timestamp, signature):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Telnyx signature")

    try:
        event = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    data = event.get("data") or {}
    if data.get("event_type") != "message.received":
        return {"received": True}

    phone, text = _inbound_message_parts(event)
    keyword = " ".join(text.upper().split())
    if not phone or keyword not in TELNYX_STOP_KEYWORDS | TELNYX_START_KEYWORDS | TELNYX_HELP_KEYWORDS:
        return {"received": True}

    user = db.query(User).filter(User.phone_number == phone).first()
    manage_url = "https://bargainhuntrs.com/settings/notifications"
    reply = None

    if keyword in TELNYX_STOP_KEYWORDS:
        if user:
            user.sms_deal_alerts = False
            db.commit()
        reply = f"BargainHuntrs: you are opted out of SMS deal alerts. Manage alerts: {manage_url}"
    elif keyword in TELNYX_START_KEYWORDS:
        paid = user and (user.subscription_tier or "").lower() in ("hunter", "pro", "agency")
        verified = user and user.phone_number and getattr(user, "phone_verified", False)
        if user and paid and verified:
            user.sms_deal_alerts = True
            db.commit()
            reply = f"BargainHuntrs: SMS deal alerts are enabled. Manage alerts: {manage_url}"
        else:
            reply = f"BargainHuntrs: SMS deal alerts require a paid plan and verified phone. Manage alerts: {manage_url}"
    elif keyword in TELNYX_HELP_KEYWORDS:
        reply = f"BargainHuntrs SMS deal alerts. Manage alerts: {manage_url}. Support: hello@bargainhuntrs.com. Msg&data rates may apply."

    if reply:
        await send_plain_sms(phone, reply)
    return {"received": True}


# ─── Niche Subscriptions ────────────────────────────────────────────────────

class NicheSubscriptionResponse(BaseModel):
    available_niches: list[dict]
    subscribed_niches: list[str]


@router.get("/niches", response_model=NicheSubscriptionResponse)
async def get_niche_subscriptions(
    current_user: User = Depends(get_current_user),
):
    """Return all available niches and the current user's subscriptions."""
    available = [
        {
            "key": n.key,
            "name": n.display_name,
            "emoji": n.emoji,
            "description": n.description,
            "typical_margin": n.typical_margin,
        }
        for n in get_all_niches()
    ]
    return NicheSubscriptionResponse(
        available_niches=available,
        subscribed_niches=current_user.subscribed_niches or [],
    )


@router.post("/niches/{niche}/subscribe")
async def subscribe_to_niche(
    niche: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Subscribe the current user to a specific niche."""
    n = get_niche(niche)
    if not n:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown niche: {niche}",
        )

    current_subs = set(current_user.subscribed_niches or [])
    current_subs.add(niche)
    current_user.subscribed_niches = list(current_subs)

    db.commit()
    db.refresh(current_user)

    return {"success": True, "subscribed_niches": current_user.subscribed_niches or []}


@router.delete("/niches/{niche}/unsubscribe")
async def unsubscribe_from_niche(
    niche: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unsubscribe the current user from a specific niche."""
    n = get_niche(niche)
    if not n:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown niche: {niche}",
        )

    current_subs = set(current_user.subscribed_niches or [])
    current_subs.discard(niche)
    current_user.subscribed_niches = list(current_subs)

    db.commit()
    db.refresh(current_user)

    return {"success": True, "subscribed_niches": current_user.subscribed_niches or []}


# --- Firebase Cloud Messaging (push notifications) ---


class FCMTokenRequest(BaseModel):
    token: str
    platform: Optional[str] = None


class PushTestRequest(BaseModel):
    title: str = "Test Push Notification"
    body: str = "This is a test from BargainHuntrs!"
    token: Optional[str] = None


def _active_push_rows(db: Session, user: User) -> list[PushDeviceToken]:
    return db.query(PushDeviceToken).filter(
        PushDeviceToken.user_id == user.id,
        PushDeviceToken.revoked_at.is_(None),
    ).all()


def _sync_legacy_push_mirror(db: Session, user: User) -> None:
    """Keep users.fcm_token as a compatibility mirror of any active device.

    New delivery logic reads push_device_tokens; the legacy single-token column
    remains only so a partially deployed old worker never loses every recipient.
    """
    rows = _active_push_rows(db, user)
    if rows:
        latest = max(rows, key=lambda r: r.last_seen_at or r.created_at or datetime.min)
        user.fcm_token = latest.token
        user.push_notifications = True
    else:
        user.fcm_token = None
        user.push_notifications = False


@router.post("/push/register")
async def register_fcm_token(
    req: FCMTokenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register or update one browser/device push token for the user.

    Tokens are per installation, not per account. Re-registering the same token
    on a different account deliberately moves that device to the new account.
    """
    token = (req.token or "").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="FCM token is required",
        )
    if len(token) > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="FCM token is too long",
        )
    platform = (req.platform or "").strip()[:40] or None

    now = datetime.utcnow()
    row = db.query(PushDeviceToken).filter(PushDeviceToken.token == token).first()
    if row is None:
        row = PushDeviceToken(
            user_id=current_user.id,
            token=token,
            platform=platform,
            created_at=now,
            last_seen_at=now,
        )
        db.add(row)
    else:
        row.user_id = current_user.id
        row.platform = platform or row.platform
        row.last_seen_at = now
        row.revoked_at = None

    current_user.fcm_token = token  # compatibility mirror during rollout
    current_user.push_notifications = True
    db.commit()

    return {"success": True, "message": "FCM token registered"}


@router.delete("/push/unregister")
async def unregister_fcm_token(
    token: Optional[str] = Query(None, description="Specific device token to revoke; omit to disable all devices"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke one registered device, or all devices when no token is supplied."""
    now = datetime.utcnow()
    rows = db.query(PushDeviceToken).filter(
        PushDeviceToken.user_id == current_user.id,
        PushDeviceToken.revoked_at.is_(None),
    )
    if token:
        rows = rows.filter(PushDeviceToken.token == token.strip())
    matched = rows.all()
    for row in matched:
        row.revoked_at = now

    db.flush()
    _sync_legacy_push_mirror(db, current_user)
    db.commit()

    return {
        "success": True,
        "message": "FCM token removed" if token else "Push notifications disabled on all devices",
        "revoked": len(matched),
    }


@router.post("/push/test")
async def test_push_notification(
    req: PushTestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a test push notification to the user's registered device(s)."""
    from app.services.firebase_service import send_push_to_tokens, is_firebase_configured
    from app.services.notification_service import clear_dead_fcm_tokens

    if not is_firebase_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Push notifications are not configured",
        )

    rows = _active_push_rows(db, current_user)
    if req.token:
        rows = [r for r in rows if r.token == req.token.strip()]
    tokens = [r.token for r in rows]

    # Rollout fallback: a pre-migration user may exist only in the legacy
    # single-token column until the startup backfill has run.
    if not tokens and current_user.fcm_token and not req.token:
        tokens = [current_user.fcm_token]

    if not tokens:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No FCM token registered. Enable push notifications first.",
        )

    result = await send_push_to_tokens(
        tokens=tokens,
        title=req.title,
        body=req.body,
        url="https://www.bargainhuntrs.com/deals",
    )
    invalid = result.get("invalid_tokens") or []
    if invalid:
        clear_dead_fcm_tokens(invalid)

    sent = int(result.get("sent") or 0)
    failed = int(result.get("failed") or 0)
    if result.get("status") != "success":
        return result
    return {
        **result,
        "status": "success" if sent > 0 else "error",
        "error": None if sent > 0 else "No registered device accepted the test push",
        "sent": sent,
        "failed": failed,
    }
