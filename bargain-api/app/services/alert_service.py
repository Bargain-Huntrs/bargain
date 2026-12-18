"""
Alert Service — Phase 1

Creates Alert records in the database and sends email notifications via Resend.

Subscription tier limits:
  - FREE:    5 alerts/day, 24hr delay
  - HUSTLER: 50 alerts/day, no delay
  - PRO:     unlimited, no delay
  - AGENCY:  unlimited, no delay

Deduplication: don't alert the same ASIN within 24h.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from html import escape as html_escape
from urllib.parse import urlparse
from typing import Optional, Union
import logging

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.affiliate_service import amazon_product_url
from app.db.models import Alert, ArbitrageDeal, User
from app.services.arbitrage import ArbitrageOpportunity
from app.services.email_service import _branded, _cta

logger = logging.getLogger(__name__)


def public_http_url(raw: Optional[str]) -> Optional[str]:
    """Return only absolute http(s) URLs safe for client links/email hrefs.

    Alert rows are created from retailer/feed data and may persist for months,
    so both newly created rows and legacy rows need this output boundary.
    Rejecting non-web schemes here prevents dashboard/mobile clients from
    rendering javascript: or otherwise unusable links as actions.
    """
    value = (raw or "").strip()
    if not value or len(value) > 2048:
        return None
    parsed = urlparse(value)
    if parsed.scheme in ("http", "https") and parsed.hostname:
        return value
    return None


def _mailing_address_html() -> str:
    """CAN-SPAM postal-address line when the owner configures it."""
    address = (getattr(settings, "MAILING_ADDRESS", "") or "").strip()
    return f"{html_escape(address)}<br />" if address else ""


# Tier configuration: (daily_limit, delay_hours)
# daily_limit of None means unlimited.
TIER_LIMITS = {
    "free": {"daily_limit": 5, "delay_hours": 24},
    "hunter": {"daily_limit": None, "delay_hours": 0},
    "pro": {"daily_limit": None, "delay_hours": 0},
    "agency": {"daily_limit": None, "delay_hours": 0},
}

# Valid alert types
VALID_ALERT_TYPES = {"arbitrage", "glitch", "clearance"}


def _normalize_tier(tier: Optional[str]) -> str:
    """Normalize subscription tier to lowercase, defaulting to free."""
    if not tier:
        return "free"
    return tier.lower().strip()


def _count_alerts_today(db: Session, user_id) -> int:
    """Count alerts created for a user in the last 24 hours."""
    cutoff = datetime.utcnow() - timedelta(hours=24)
    return db.query(Alert).filter(
        Alert.user_id == user_id,
        Alert.created_at >= cutoff,
    ).count()


def _recent_alert_for_asin(db: Session, user_id, asin: str) -> Optional[Alert]:
    """Check if an alert was already created for this ASIN in the last 24h."""
    cutoff = datetime.utcnow() - timedelta(hours=24)
    # The ASIN is embedded in the title or description; we search by source_url
    # which contains the Amazon product URL including the ASIN.
    return db.query(Alert).filter(
        Alert.user_id == user_id,
        or_(
            Alert.source_url.ilike(f"%{asin}%"),
            Alert.description.ilike(f"%{asin}%"),
        ),
        Alert.created_at >= cutoff,
    ).first()


def user_in_quiet_hours(user: User) -> bool:
    """Whether the user is currently inside their quiet-hours window.

    Quiet hours are evaluated in the user's timezone (alert_timezone, IANA
    name; UTC when unset or invalid). A window crossing midnight (e.g.
    22 → 7) is handled correctly. Both ends unset = no quiet hours.
    """
    start = getattr(user, "quiet_start_hour", None)
    end = getattr(user, "quiet_end_hour", None)
    if start is None or end is None:
        return False
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(user.alert_timezone) if getattr(user, "alert_timezone", None) else ZoneInfo("UTC")
        hour = datetime.now(tz).hour
    except Exception:
        hour = datetime.utcnow().hour
    if start == end:
        return True  # 24h quiet = alerts off
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


def _build_alert_from_opportunity(
    user_id,
    opp: Union[ArbitrageOpportunity, ArbitrageDeal],
) -> Alert:
    """Build an Alert record from an ArbitrageOpportunity or ArbitrageDeal."""
    # Determine alert type from deal tier
    deal_tier = getattr(opp, "deal_tier", "arbitrage")
    alert_type = deal_tier if deal_tier in VALID_ALERT_TYPES else "arbitrage"

    # Extract fields (works for both ArbitrageOpportunity and ArbitrageDeal)
    title = getattr(opp, "title", "Unknown Product")
    asin = getattr(opp, "asin", "")
    buy_price = getattr(opp, "buy_price", Decimal("0"))
    sell_price = getattr(opp, "sell_price", Decimal("0"))
    buy_url = getattr(opp, "buy_url", "")

    # Profit info
    profit = getattr(opp, "profit", None)
    if profit:
        net_profit = profit.net_profit
        roi = profit.roi
    else:
        net_profit = getattr(opp, "net_profit", None)
        roi = getattr(opp, "roi", None)

    profit_float = float(net_profit) if net_profit is not None else None
    roi_pct = f" ({float(roi)*100:.0f}% ROI)" if roi is not None else ""

    alert_title = f"[{alert_type.upper()}] {title[:80]}"
    description = (
        f"ASIN: {asin}\n"
        f"Buy Price: ${float(buy_price):.2f}\n"
        f"Sell Price: ${float(sell_price):.2f}\n"
        f"Net Profit: ${profit_float:.2f}{roi_pct}" if profit_float is not None
        else f"ASIN: {asin}\nBuy: ${float(buy_price):.2f}\nSell: ${float(sell_price):.2f}"
    )

    return Alert(
        user_id=user_id,
        type=alert_type,
        title=alert_title,
        description=description,
        source_url=public_http_url(buy_url) or amazon_product_url(asin) or None,
        potential_profit=Decimal(str(profit_float)) if profit_float is not None else None,
        status="pending",
    )


def _send_email(to_email: str, subject: str, html_body: str) -> bool:
    """Send an email via Resend. Returns True on success, False on failure."""
    # Feed-derived titles can contain CRLF/whitespace. Subjects are headers,
    # not HTML, so collapse them to one bounded line before handing to Resend.
    subject = " ".join((subject or "").split())[:160] or "BargainHuntrs deal alert"
    if not settings.RESEND_API_KEY:
        logger.info(f"[EMAIL CONSOLE] To: {to_email} | Subject: {subject}")
        logger.info(f"[EMAIL CONSOLE] Body: {html_body[:200]}")
        return False

    try:
        import resend
        resend.api_key = settings.RESEND_API_KEY

        params = {
            "from": settings.ALERT_FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        }
        response = resend.Emails.send(params)
        logger.info(f"Email sent to {to_email}: {response}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False


def _build_email_html(alert: Alert) -> str:
    """Build a branded, escaped HTML email body for an alert.

    Deal titles/descriptions originate in retailer/aggregator feeds and must
    never become raw HTML. Likewise only http(s) source URLs may become links.
    """
    title = html_escape(alert.title or "BargainHuntrs deal alert")
    description = html_escape(alert.description or "")
    profit_str = ""
    if alert.potential_profit is not None:
        profit_str = f"<p><strong>Potential profit estimate:</strong> ${float(alert.potential_profit):.2f}. Verify live prices, fees, and demand before buying.</p>"

    url_link = ""
    disclosure = ""
    safe_url = public_http_url(alert.source_url)
    if safe_url:
        escaped_url = html_escape(safe_url, quote=True)
        url_link = _cta(escaped_url, "View Deal")
        disclosure = (
            '<p style="color:#6b7280;font-size:12px;margin-top:4px;">Deal links may be affiliate links — '
            'BargainHuntrs may earn a commission at no extra cost to you.</p>'
        )

    preferences_url = "https://bargainhuntrs.com/settings/notifications"
    body = f"""
        <div style="background:#f8fafc;padding:16px;border-radius:8px;margin:4px 0 16px;">
            <pre style="white-space:pre-wrap;font-family:Arial,sans-serif;font-size:14px;line-height:1.5;color:#1f2937;margin:0;">{description}</pre>
        </div>
        {profit_str}
        {url_link}
        {disclosure}
        <p style="color:#6b7280;font-size:13px;">Prices and availability can change quickly. Verify the live merchant price before buying.</p>
    """
    footer = (
        "You received this because email deal alerts are enabled on your verified BargainHuntrs account.<br />"
        f"{_mailing_address_html()}"
        f'<a href="{preferences_url}" style="color:#2563eb;text-decoration:underline;">Turn off or change alert emails</a>'
    )
    return _branded(
        preheader="BargainHuntrs deal alert",
        heading=title,
        body=body,
        footer_note=footer,
    )


def finish_alert_delivery(db: Session, user: User, alert: Alert) -> Alert:
    """Apply channel preferences, quiet hours, and tier delay to a saved alert.

    The alert row is the durable user-facing inbox record. Email preference
    and verification state only control whether mail is attempted; they do
    not erase the dashboard alert itself.
    """
    email_allowed = (
        getattr(user, "email_deal_alerts", True) is not False
        and bool(getattr(user, "email_verified", False))
    )
    if not email_allowed:
        alert.status = "pending"
        db.commit()
        return alert

    tier = _normalize_tier(getattr(user, "subscription_tier", None))
    tier_config = TIER_LIMITS.get(tier, TIER_LIMITS["free"])
    delay_hours = tier_config["delay_hours"]
    in_quiet_hours = user_in_quiet_hours(user)

    if delay_hours == 0 and not in_quiet_hours:
        html = _build_email_html(alert)
        sent = _send_email(user.email, alert.title, html)
        if sent:
            alert.status = "sent"
            alert.sent_at = datetime.utcnow()
        else:
            alert.status = "logged"
    else:
        alert.status = "delayed"
    db.commit()
    return alert


def create_alert_for_opportunity(
    db: Session,
    user: User,
    opp: Union[ArbitrageOpportunity, ArbitrageDeal],
) -> Optional[Alert]:
    """Create an alert for an arbitrage opportunity.

    Respects subscription tier limits and deduplication rules.

    Args:
        db: Database session
        user: User to alert
        opp: ArbitrageOpportunity or ArbitrageDeal

    Returns:
        The created Alert record, or None if skipped (dedup/limit/delay).
    """
    deal_tier = getattr(opp, "deal_tier", "arbitrage")
    if deal_tier == "glitch" and getattr(user, "glitch_alerts", True) is False:
        logger.info(f"Skipping glitch alert for user {user.id} — extreme-drop alerts disabled")
        return None

    tier = _normalize_tier(user.subscription_tier)
    tier_config = TIER_LIMITS.get(tier, TIER_LIMITS["free"])

    asin = getattr(opp, "asin", "")
    if not asin:
        logger.warning("Cannot create alert: no ASIN on opportunity")
        return None

    # Deduplication: skip if same ASIN alerted in last 24h
    if _recent_alert_for_asin(db, user.id, asin):
        logger.info(f"Skipping alert for ASIN {asin} — already alerted in last 24h")
        return None

    # Tier limit + personal cap: the stricter of the two wins. A personal
    # cap of 0 means "no personal cap" (tier limit still applies).
    daily_limit = tier_config["daily_limit"]
    personal_cap = getattr(user, "alert_max_per_day", 0) or 0
    if personal_cap > 0 and (daily_limit is None or personal_cap < daily_limit):
        daily_limit = personal_cap
    if daily_limit is not None:
        today_count = _count_alerts_today(db, user.id)
        if today_count >= daily_limit:
            logger.info(
                f"Skipping alert for user {user.id} — daily limit reached "
                f"({today_count}/{daily_limit} for tier '{tier}')"
            )
            return None

    alert = _build_alert_from_opportunity(user.id, opp)
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return finish_alert_delivery(db, user, alert)


def send_due_delayed_alerts(db: Session, batch_size: int = 50) -> dict:
    """Deliver delayed alert emails whose deferral window has ended.

    FREE-tier alerts are deferred for 24 hours and quiet-hours alerts until
    the user leaves the quiet window. Without this sweeper those rows stayed
    ``delayed`` forever even though pricing/settings promise email alerts.
    The creation-time daily cap remains authoritative; this worker only
    completes delivery for alerts that were already allowed into the queue.
    """
    now = datetime.utcnow()
    rows = (
        db.query(Alert, User)
        .join(User, Alert.user_id == User.id)
        .filter(Alert.status == "delayed")
        .order_by(Alert.created_at.asc())
        .limit(batch_size)
        .all()
    )

    sent = skipped = suppressed = failed = 0
    for alert, user in rows:
        if not getattr(user, "is_active", False):
            alert.status = "suppressed"
            suppressed += 1
            continue
        if getattr(user, "email_deal_alerts", True) is False or not getattr(user, "email_verified", False):
            alert.status = "suppressed"
            suppressed += 1
            continue
        if alert.type == "glitch" and getattr(user, "glitch_alerts", True) is False:
            alert.status = "suppressed"
            suppressed += 1
            continue
        if user_in_quiet_hours(user):
            skipped += 1
            continue

        tier = _normalize_tier(getattr(user, "subscription_tier", None))
        delay_hours = TIER_LIMITS.get(tier, TIER_LIMITS["free"])["delay_hours"]
        if delay_hours and alert.created_at and alert.created_at > now - timedelta(hours=delay_hours):
            skipped += 1
            continue

        html = _build_email_html(alert)
        if _send_email(user.email, alert.title, html):
            alert.status = "sent"
            alert.sent_at = now
            sent += 1
        else:
            # Missing Resend configuration or a provider failure should not
            # create an infinite retry storm. The dashboard row remains and
            # the state makes clear it was logged rather than emailed.
            alert.status = "logged"
            failed += 1

    db.commit()
    return {"scanned": len(rows), "sent": sent, "skipped": skipped, "suppressed": suppressed, "failed": failed}


def send_test_alert(db: Session, user: User) -> Alert:
    """Send a test alert to verify email setup.

    Args:
        db: Database session
        user: User to send test alert to

    Returns:
        The created test Alert record.
    """
    alert = Alert(
        user_id=user.id,
        type="arbitrage",
        title="[TEST] BargainHuntrs Alert System Test",
        description=(
            "This is a test alert to verify your email notification setup.\n"
            "If you received this email, alerts are working correctly!"
        ),
        source_url="https://bargainhuntrs.com",
        potential_profit=Decimal("0.00"),
        status="pending",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    html = _build_email_html(alert)
    sent = _send_email(user.email, alert.title, html)
    if sent:
        alert.status = "sent"
        alert.sent_at = datetime.utcnow()
    else:
        alert.status = "logged"
    db.commit()
    db.refresh(alert)

    return alert
