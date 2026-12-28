"""
Alert Service — Phase 1

Creates Alert records in the database and sends email notifications via Resend.

Subscription tier limits:
  - FREE:    5 alerts/day, 24hr delay
  - HUNTER:  20 alerts/day, no delay
  - PRO:     50 alerts/day, no delay
  - AGENCY:  100 alerts/day, no delay

Deduplication: don't alert the same ASIN within 7 days. Delayed mail older
than 36h is treated as stale and is not sent because deal prices are time-
sensitive.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from html import escape as html_escape
from typing import Optional, Union
import logging

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.affiliate_service import amazon_product_url
from app.db.models import Alert, ArbitrageDeal, User
from app.services.arbitrage import ArbitrageOpportunity
from app.services.email_service import _branded, _cta
from app.services.url_safety import public_http_url

logger = logging.getLogger(__name__)


def _mailing_address_html() -> str:
    """CAN-SPAM postal-address line when the owner configures it."""
    address = (getattr(settings, "MAILING_ADDRESS", "") or "").strip()
    return f"{html_escape(address)}<br />" if address else ""


# Tier configuration: (daily_limit, delay_hours)
# daily_limit of None means unlimited.
TIER_LIMITS = {
    "free": {"daily_limit": 5, "delay_hours": 24},
    "hunter": {"daily_limit": 20, "delay_hours": 0},
    "pro": {"daily_limit": 50, "delay_hours": 0},
    "agency": {"daily_limit": 100, "delay_hours": 0},
}

# 30 days: recurring promos (same ASIN cycling through deal cards) were
# re-alerting on every >7d loop. Identical-price recurrences are now also
# suppressed at insert in amazon_deals_scraper.save_deals_to_database.
ALERT_DEDUP_WINDOW = timedelta(days=30)
DELAYED_ALERT_MAX_AGE = timedelta(hours=36)
ROUTINE_DIGEST_MIN_INTERVAL = timedelta(hours=4)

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


def _recent_routine_digest(db: Session, user_id, now: datetime) -> Optional[Alert]:
    """Return a recently sent routine digest row if the user is in cooldown."""
    cutoff = now - ROUTINE_DIGEST_MIN_INTERVAL
    return db.query(Alert).filter(
        Alert.user_id == user_id,
        Alert.status == "sent",
        Alert.sent_at != None,
        Alert.sent_at >= cutoff,
        Alert.type.in_(["arbitrage", "clearance"]),
    ).first()


def _recent_alert_for_asin(db: Session, user_id, asin: str) -> Optional[Alert]:
    """Check if an alert was already created for this ASIN recently."""
    cutoff = datetime.utcnow() - ALERT_DEDUP_WINDOW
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
        from app.services.postmaster import try_postmaster

        pm = try_postmaster("bargain.transactional", to_email, subject, html_body)
        if pm == "sent":
            logger.info(f"Email sent to {to_email} via postmaster")
            return True
        if pm == "stop":
            return False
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


def _alert_card_html(alert: Alert, show_title: bool = False) -> str:
    """Build the escaped per-alert content block used by single/digest email."""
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

    title_html = (
        f'<h2 style="font-family:Arial,sans-serif;font-size:16px;line-height:1.35;color:#111827;margin:0 0 8px;">{title}</h2>'
        if show_title else ""
    )
    return f"""
        {title_html}
        <div style="background:#f8fafc;padding:16px;border-radius:8px;margin:4px 0 16px;">
            <pre style="white-space:pre-wrap;font-family:Arial,sans-serif;font-size:14px;line-height:1.5;color:#1f2937;margin:0;">{description}</pre>
        </div>
        {profit_str}
        {url_link}
        {disclosure}
    """


def _alert_email_footer() -> str:
    preferences_url = "https://bargainhuntrs.com/settings/notifications"
    return (
        "You received this because email deal alerts are enabled on your verified BargainHuntrs account.<br />"
        f"{_mailing_address_html()}"
        f'<a href="{preferences_url}" style="color:#2563eb;text-decoration:underline;">Turn off or change alert emails</a>'
    )


def _build_email_html(alert: Alert) -> str:
    """Build a branded, escaped HTML email body for one alert."""
    title = html_escape(alert.title or "BargainHuntrs deal alert")
    body = f"""
        {_alert_card_html(alert)}
        <p style="color:#6b7280;font-size:13px;">Prices and availability can change quickly. Verify the live merchant price before buying.</p>
    """
    return _branded(
        preheader="BargainHuntrs deal alert",
        heading=title,
        body=body,
        footer_note=_alert_email_footer(),
    )


def _build_digest_email_html(alerts: list[Alert]) -> str:
    """Build one escaped email containing multiple due delayed alerts.

    Free-tier alerts mature in batches because the scanner runs hourly. Sending
    one email per row turned a normal five-alert batch into five near-simultaneous
    emails and multiplied Resend usage, so the sweeper delivers them as a digest.
    """
    count = len(alerts)
    cards = "\n<hr style=\"border:none;border-top:1px solid #e5e7eb;margin:20px 0;\" />\n".join(
        _alert_card_html(alert, show_title=True) for alert in alerts
    )
    body = f"""
        <p style="color:#374151;font-size:14px;line-height:1.5;">These {count} delayed deal alerts are ready. They are grouped into one email so fresh alerts do not arrive as a rapid-fire sequence.</p>
        {cards}
        <p style="color:#6b7280;font-size:13px;">Prices and availability can change quickly. Verify the live merchant price before buying.</p>
    """
    return _branded(
        preheader=f"{count} BargainHuntrs deal alerts",
        heading=f"{count} BargainHuntrs deal alerts",
        body=body,
        footer_note=_alert_email_footer(),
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

    # Ordinary arbitrage/clearance alerts are never one-email-per-deal, even
    # for paid tiers. They mature into the 15-minute digest sweep. Only rare
    # time-sensitive glitch/extreme-drop alerts use the immediate path.
    batch_in_digest = alert.type in {"arbitrage", "clearance"}
    if delay_hours == 0 and not in_quiet_hours and not batch_in_digest:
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

    # Deduplication: skip if same ASIN was already alerted recently. The scan
    # often rediscovers the same long-lived retail markdowns every day; a 24h
    # window turned that into a daily duplicate email loop.
    if _recent_alert_for_asin(db, user.id, asin):
        logger.info(f"Skipping alert for ASIN {asin} — already alerted within dedup window")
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


def send_due_delayed_alerts(db: Session, batch_size: int = 250) -> dict:
    """Deliver delayed alert emails whose deferral window has ended.

    FREE-tier alerts are deferred for 24 hours and quiet-hours alerts until
    the user leaves the quiet window. Rows older than ``DELAYED_ALERT_MAX_AGE``
    are never mailed: a two-month-old arbitrage price is stale, misleading, and
    pure provider cost. Due rows are grouped into one digest email per user per
    sweep so a normal batch does not become several near-simultaneous emails.
    """
    now = datetime.utcnow()
    stale_cutoff = now - DELAYED_ALERT_MAX_AGE
    # Self-heal future backlog rows instead of letting them sit in users'
    # dashboards as permanently "delayed". Cleanup is a status transition, not
    # deletion; the alert records remain available for audit/support.
    stale_suppressed = (
        db.query(Alert)
        .filter(Alert.status == "delayed")
        .filter(Alert.created_at < stale_cutoff)
        .update({Alert.status: "suppressed"}, synchronize_session=False)
    ) or 0
    rows = (
        db.query(Alert, User)
        .join(User, Alert.user_id == User.id)
        .filter(Alert.status == "delayed")
        .filter(Alert.created_at >= stale_cutoff)
        .order_by(Alert.user_id.asc(), Alert.created_at.asc())
        .limit(batch_size)
        .all()
    )

    sent = skipped = suppressed = failed = stale_skipped = emails_sent = 0
    deliverable: dict[object, dict] = {}
    digest_cooldown: dict[object, bool] = {}
    for alert, user in rows:
        # Keep the runtime check as well as the query filter: tests and any
        # caller-supplied sessions must not be able to mail stale backlog rows.
        if alert.created_at and alert.created_at < stale_cutoff:
            stale_skipped += 1
            continue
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

        if user.id not in digest_cooldown:
            digest_cooldown[user.id] = _recent_routine_digest(db, user.id, now) is not None
        if digest_cooldown[user.id]:
            # Leave the rows delayed. They will ride the next digest window
            # instead of becoming a second email minutes after the first.
            skipped += 1
            continue

        bucket = deliverable.setdefault(user.id, {"user": user, "alerts": []})
        bucket["alerts"].append(alert)

    for bucket in deliverable.values():
        user = bucket["user"]
        user_alerts = bucket["alerts"]
        if len(user_alerts) == 1:
            subject = user_alerts[0].title
            html = _build_email_html(user_alerts[0])
        else:
            subject = f"{len(user_alerts)} BargainHuntrs deal alerts"
            html = _build_digest_email_html(user_alerts)

        if _send_email(user.email, subject, html):
            for alert in user_alerts:
                alert.status = "sent"
                alert.sent_at = now
            sent += len(user_alerts)
            emails_sent += 1
        else:
            # Missing Resend configuration or a provider failure should not
            # create an infinite retry storm. The dashboard rows remain and the
            # state makes clear they were logged rather than emailed.
            for alert in user_alerts:
                alert.status = "logged"
            failed += len(user_alerts)

    db.commit()
    return {
        "scanned": len(rows),
        "sent": sent,
        "skipped": skipped,
        "suppressed": suppressed,
        "failed": failed,
        "stale_skipped": stale_skipped,
        "stale_suppressed": stale_suppressed,
        "emails_sent": emails_sent,
    }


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
