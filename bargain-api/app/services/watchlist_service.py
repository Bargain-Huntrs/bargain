"""Watchlist price monitoring and target-price alerts."""

import asyncio
import ipaddress
import logging
import socket
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional
from urllib.parse import urlparse

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import Alert, PriceSnapshot, User, WatchlistItem
from app.services.alert_service import (
    TIER_LIMITS,
    _count_alerts_today,
    _normalize_tier,
    finish_alert_delivery,
)
from app.services.scraper import fetch_price

logger = logging.getLogger(__name__)

WATCHLIST_SCAN_INTERVAL_HOURS = 12


def retailer_label_from_url(url: str) -> str:
    """Return a bounded retailer label for PriceSnapshot.retailer."""
    host = (urlparse(url).hostname or "unknown").lower()
    if host.startswith("www."):
        host = host[4:]
    return host[:100]


async def validate_public_retailer_url(raw_url: str) -> str:
    """Validate a user-supplied retailer URL against SSRF abuse."""
    parsed = urlparse((raw_url or "").strip())
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only http/https URLs are allowed.")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="URLs with embedded credentials are not allowed.")
    hostname = (parsed.hostname or "").rstrip(".").lower()
    if not hostname:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid URL — no hostname.")
    try:
        port = parsed.port
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid URL port.")
    if port not in (None, 80, 443):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only standard HTTP/HTTPS ports are allowed.")

    try:
        literal_ip = ipaddress.ip_address(hostname)
        candidates = [literal_ip]
    except ValueError:
        try:
            infos = await asyncio.to_thread(
                socket.getaddrinfo, hostname, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM
            )
        except socket.gaierror:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Retailer hostname could not be resolved.")
        candidates = []
        for info in infos:
            try:
                candidates.append(ipaddress.ip_address(info[4][0]))
            except ValueError:
                continue

    if not candidates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Retailer hostname could not be resolved.")
    if any(not ip.is_global for ip in candidates):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Internal/private IPs are not allowed.")
    return raw_url.strip()


async def fetch_watchlist_price_bounded(url: str) -> tuple[Decimal | None, str | None]:
    """Scrape a watchlist price with a hard user-facing latency budget."""
    try:
        return await asyncio.wait_for(fetch_price(url, allow_redirects=False), timeout=8.0)
    except asyncio.TimeoutError:
        return None, None


def _retailer_entries(item: WatchlistItem) -> list[dict]:
    retailers = item.retailers if isinstance(item.retailers, list) else []
    entries: list[dict] = []
    for entry in retailers:
        entries.append(dict(entry) if isinstance(entry, dict) else {})
    if not entries:
        entries.append({})
    return entries


def _parse_metadata_datetime(value) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


def _mark_check_metadata(item: WatchlistItem, *, error: Optional[str] = None) -> list[dict]:
    entries = _retailer_entries(item)
    entries[0]["checked_at"] = datetime.utcnow().isoformat()
    if error:
        entries[0]["check_error"] = error
    else:
        entries[0].pop("check_error", None)
    item.retailers = entries
    return entries


def mark_watchlist_check_failure(item: WatchlistItem, error: str) -> None:
    _mark_check_metadata(item, error=error)


def watchlist_item_due(item: WatchlistItem, now: Optional[datetime] = None, interval_hours: int = WATCHLIST_SCAN_INTERVAL_HOURS) -> bool:
    now = now or datetime.utcnow()
    entries = _retailer_entries(item)
    checked_at = _parse_metadata_datetime(entries[0].get("checked_at"))
    if checked_at is None:
        return True
    return checked_at <= now - timedelta(hours=interval_hours)


def create_watchlist_target_alert(db: Session, user: User, item: WatchlistItem, price: Decimal, url: str) -> Optional[Alert]:
    """Create the durable inbox alert for a target-price crossing."""
    tier = _normalize_tier(getattr(user, "subscription_tier", None))
    tier_config = TIER_LIMITS.get(tier, TIER_LIMITS["free"])
    daily_limit = tier_config["daily_limit"]
    personal_cap = getattr(user, "alert_max_per_day", 0) or 0
    if personal_cap > 0 and (daily_limit is None or personal_cap < daily_limit):
        daily_limit = personal_cap
    if daily_limit is not None and _count_alerts_today(db, user.id) >= daily_limit:
        logger.info(f"Skipping watchlist alert for user {user.id} — daily limit reached")
        return None

    target = Decimal(str(item.target_price))
    alert = Alert(
        user_id=user.id,
        type="watchlist_target",
        title=f"Target price hit: {item.item_name[:90]}",
        description=(
            f"{item.item_name}\n"
            f"Current price: ${float(price):.2f}\n"
            f"Your target: ${float(target):.2f}\n"
            "Verify the live merchant price, shipping, taxes, and availability before buying."
        ),
        source_url=url,
        potential_profit=None,
        status="pending",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return finish_alert_delivery(db, user, alert)


async def refresh_watchlist_item_price(
    db: Session,
    item: WatchlistItem,
    user: Optional[User] = None,
    url: Optional[str] = None,
) -> tuple[Decimal | None, Optional[Alert]]:
    """Refresh one item, snapshot the price, and alert on a target crossing."""
    entries = _retailer_entries(item)
    url = url or entries[0].get("url")
    if not url:
        mark_watchlist_check_failure(item, "missing_url")
        db.commit()
        return None, None

    price, _ = await fetch_watchlist_price_bounded(url)
    if price is None:
        mark_watchlist_check_failure(item, "price_unavailable")
        db.commit()
        return None, None

    entries = _mark_check_metadata(item)
    entries[0]["price"] = float(price)
    previous_hit = bool(entries[0].get("target_hit"))
    target_hit = item.target_price is not None and price <= Decimal(str(item.target_price))

    item.current_price = price
    item.retailers = entries
    snapshot = PriceSnapshot(
        item_id=str(item.id),
        retailer=retailer_label_from_url(url),
        price=price,
    )
    db.add(snapshot)

    alert = None
    if target_hit and not previous_hit:
        entries[0]["target_hit"] = True
        entries[0]["target_alerted_at"] = datetime.utcnow().isoformat()
        entries[0]["target_alerted_price"] = float(price)
        item.retailers = entries
        if user is None:
            user = db.query(User).filter(User.id == item.user_id).first()
        if user is not None and getattr(user, "is_active", False):
            alert = create_watchlist_target_alert(db, user, item, price, url)
    elif not target_hit and previous_hit:
        entries[0]["target_hit"] = False
        entries[0].pop("target_alerted_price", None)
        item.retailers = entries

    db.commit()
    db.refresh(item)
    return price, alert


async def scan_due_watchlist_items(db: Session, batch_size: int = 20) -> dict:
    """Refresh a bounded batch of due watchlist rows and emit target alerts."""
    now = datetime.utcnow()
    items = db.query(WatchlistItem).all()

    def last_checked(item: WatchlistItem) -> datetime:
        entries = _retailer_entries(item)
        return _parse_metadata_datetime(entries[0].get("checked_at")) or datetime.min

    due = [item for item in items if watchlist_item_due(item, now)]
    due.sort(key=last_checked)
    due = due[:batch_size]

    refreshed = failed = alerts = skipped = 0
    for item in due:
        entries = _retailer_entries(item)
        raw_url = entries[0].get("url") or ""
        try:
            url = await validate_public_retailer_url(raw_url)
        except Exception as exc:
            mark_watchlist_check_failure(item, "invalid_url")
            db.commit()
            failed += 1
            logger.warning(f"Watchlist item {item.id} skipped — invalid legacy URL: {exc}")
            continue

        user = db.query(User).filter(User.id == item.user_id, User.is_active == True).first()
        if user is None:
            mark_watchlist_check_failure(item, "inactive_user")
            db.commit()
            skipped += 1
            continue

        try:
            price, alert = await refresh_watchlist_item_price(db, item, user=user, url=url)
            if price is None:
                failed += 1
            else:
                refreshed += 1
            if alert is not None:
                alerts += 1
        except Exception as exc:
            db.rollback()
            failed += 1
            logger.warning(f"Watchlist item {item.id} refresh failed: {exc}")

    return {
        "scanned": len(due),
        "refreshed": refreshed,
        "failed": failed,
        "alerts": alerts,
        "skipped": skipped,
    }
