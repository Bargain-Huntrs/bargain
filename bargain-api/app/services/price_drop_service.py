"""Price-drop detection + batched watch-digest delivery.

Flow
----
1. Ingestion refresh sites call ``note_price_change(db, deal_id, old, new)``
   when an existing deal's buy_price is updated. If the price dropped,
   matching watches (any-drop or target hit) get a pending
   PriceDropNotification row. The call NEVER raises — a notification bug
   must not be able to break a feed sync.
2. New-deal ingestion separately queues StoreMatchNotification rows for
   retailer-level watches.
3. The scheduler's flush loop calls ``flush_price_drop_emails(db)`` every
   15 minutes. Both pending types are batched into ONE watch-digest email
   per user, and a user receives at most one digest per DEBOUNCE_HOURS
   window — rows that arrive while debounced ride the next window's batch.
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Optional

logger = logging.getLogger(__name__)

MIN_DROP = Decimal("0.01")
# Max one alert email per user per day — 20h so a daily-ish cadence doesn't
# drift later and later.
DEBOUNCE_HOURS = 20
# Cap per email; overflow rows stay pending for the next batch.
MAX_DROPS_PER_EMAIL = 20
MAX_SEND_ATTEMPTS = 3


def _dec(value) -> Optional[Decimal]:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def note_price_change(db, deal_id, old_price, new_price) -> int:
    """Queue price-drop notifications for watchers of a deal. Never raises.

    Returns the number of notification rows created.
    """
    try:
        old = _dec(old_price)
        new = _dec(new_price)
        if old is None or new is None or new <= 0:
            return 0
        if new >= old or (old - new) < MIN_DROP:
            return 0

        from app.db.models import DealWatch, PriceDropNotification, User

        watches = db.query(DealWatch).filter(DealWatch.deal_id == deal_id).all()
        if not watches:
            return 0

        created = 0
        refreshed = False
        for watch in watches:
            try:
                # Targeted watches only fire when the target is actually hit;
                # untargeted watches fire on any drop.
                if watch.target_price is not None and new > Decimal(str(watch.target_price)):
                    continue

                user = db.query(User).filter(User.id == watch.user_id).first()
                if user is None or not getattr(user, "is_active", False):
                    continue
                if getattr(user, "price_drop_alerts_enabled", True) is False:
                    continue
                if getattr(user, "email_deal_alerts", True) is False:
                    continue

                # One pending row per user+deal at a time — repeat detections
                # of the same drop must not multiply email lines.
                pending = (
                    db.query(PriceDropNotification)
                    .filter(
                        PriceDropNotification.user_id == watch.user_id,
                        PriceDropNotification.deal_id == deal_id,
                        PriceDropNotification.status == "pending",
                    )
                    .first()
                )
                if pending is not None:
                    # Refresh to the newest (lower) price so the eventual
                    # email reflects the best current facts.
                    if new < Decimal(str(pending.new_price)):
                        pending.new_price = new
                        refreshed = True
                    continue

                # Don't re-notify a drop the user was already emailed about at
                # this same price level (e.g. ingestion re-detecting it).
                already_sent = (
                    db.query(PriceDropNotification)
                    .filter(
                        PriceDropNotification.user_id == watch.user_id,
                        PriceDropNotification.deal_id == deal_id,
                        PriceDropNotification.status == "sent",
                        PriceDropNotification.new_price <= new,
                    )
                    .first()
                )
                if already_sent is not None:
                    continue

                db.add(
                    PriceDropNotification(
                        user_id=watch.user_id,
                        deal_id=deal_id,
                        watch_id=watch.id,
                        old_price=old,
                        new_price=new,
                        status="pending",
                        attempts=0,
                        created_at=datetime.utcnow(),
                    )
                )
                created += 1
            except Exception as exc:
                logger.warning(f"price-drop: watch {getattr(watch, 'id', '?')} eval failed: {exc}")
                continue

        if created or refreshed:
            db.commit()
        else:
            db.rollback()
        return created
    except Exception as exc:
        # CRITICAL: notification errors must never break ingestion.
        try:
            db.rollback()
        except Exception:
            pass
        logger.warning(f"price-drop detection skipped for deal {deal_id}: {exc}")
        return 0


def _user_debounced(db, user_id, now) -> bool:
    """True when any watch-digest type was sent inside the shared window.

    Price drops and store matches ride the SAME email batch and therefore
    share one debounce clock — a user can never receive separate digest
    spikes just because two watch types fired together.
    """
    from app.db.models import PriceDropNotification, StoreMatchNotification

    cutoff = now - timedelta(hours=DEBOUNCE_HOURS)
    for model in (PriceDropNotification, StoreMatchNotification):
        recent = (
            db.query(model)
            .filter(
                model.user_id == user_id,
                model.status == "sent",
                model.sent_at != None,  # noqa: E711
                model.sent_at >= cutoff,
            )
            .first()
        )
        if recent is not None:
            return True
    return False


def flush_price_drop_emails(db) -> dict:
    """Send ONE batched watch-digest email per eligible user.

    The digest combines pending price-drop rows and pending store-match rows.
    Max one email per user per DEBOUNCE_HOURS across BOTH types; debounced
    users keep their rows pending for the next window. Per-user failure
    isolation — one bad send never blocks the others.
    """
    from app.db.models import ArbitrageDeal, PriceDropNotification, StoreMatchNotification, User
    from app.services.email_service import send_price_drop_alert_email

    stats = {
        "users": 0,
        "sent": 0,
        "debounced": 0,
        "failed": 0,
        "rows_sent": 0,
        "store_rows_sent": 0,
    }
    now = datetime.utcnow()

    price_user_ids = [
        row[0]
        for row in db.query(PriceDropNotification.user_id)
        .filter(PriceDropNotification.status == "pending")
        .distinct()
        .all()
    ]
    store_user_ids = [
        row[0]
        for row in db.query(StoreMatchNotification.user_id)
        .filter(StoreMatchNotification.status == "pending")
        .distinct()
        .all()
    ]
    user_ids = list(dict.fromkeys(price_user_ids + store_user_ids))
    stats["users"] = len(user_ids)

    for user_id in user_ids:
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if (
                user is None
                or not getattr(user, "is_active", False)
                or getattr(user, "price_drop_alerts_enabled", True) is False
                or getattr(user, "email_deal_alerts", True) is False
            ):
                continue

            if _user_debounced(db, user_id, now):
                stats["debounced"] += 1
                continue

            price_rows = (
                db.query(PriceDropNotification)
                .filter(
                    PriceDropNotification.user_id == user_id,
                    PriceDropNotification.status == "pending",
                )
                .order_by(PriceDropNotification.created_at.asc())
                .limit(MAX_DROPS_PER_EMAIL)
                .all()
            )

            drops = []
            for row in price_rows:
                deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == row.deal_id).first()
                if deal is None or deal.status != "active":
                    # Deal is gone/dead — drop the row quietly.
                    row.status = "failed"
                    row.attempts = (row.attempts or 0) + 1
                    continue
                drops.append(
                    {
                        "title": deal.title,
                        "deal_id": str(deal.id),
                        "old_price": float(row.old_price),
                        "new_price": float(row.new_price),
                        "retailer": deal.retailer or deal.buy_platform or "",
                    }
                )

            price_sendable = [r for r in price_rows if r.status == "pending"]

            # Store matches share the exact same per-email budget. Overflow
            # rows remain pending and ride the next digest window — no
            # per-deal mail, no unbounded ingestion-burst emails.
            remaining = max(0, MAX_DROPS_PER_EMAIL - len(price_sendable))
            store_rows = []
            if remaining:
                store_rows = (
                    db.query(StoreMatchNotification)
                    .filter(
                        StoreMatchNotification.user_id == user_id,
                        StoreMatchNotification.status == "pending",
                    )
                    .order_by(StoreMatchNotification.created_at.asc())
                    .limit(remaining)
                    .all()
                )

            store_matches = []
            for row in store_rows:
                deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == row.deal_id).first()
                if deal is None or deal.status != "active":
                    row.status = "failed"
                    row.attempts = (row.attempts or 0) + 1
                    continue
                store_matches.append(
                    {
                        "title": deal.title,
                        "deal_id": str(deal.id),
                        "price": float(deal.buy_price or 0),
                        "retailer": row.retailer or deal.retailer or deal.buy_platform or "",
                    }
                )

            store_sendable = [r for r in store_rows if r.status == "pending"]
            sendable = price_sendable + store_sendable
            if not drops and not store_matches:
                db.commit()
                continue

            ok = send_price_drop_alert_email(
                user.email,
                drops,
                first_name=user.first_name,
                store_matches=store_matches,
            )
            if ok:
                for row in sendable:
                    row.status = "sent"
                    row.sent_at = now
                stats["sent"] += 1
                stats["rows_sent"] += len(sendable)
                stats["store_rows_sent"] += len(store_sendable)
            else:
                for row in sendable:
                    row.attempts = (row.attempts or 0) + 1
                    if row.attempts >= MAX_SEND_ATTEMPTS:
                        row.status = "failed"
                stats["failed"] += 1
            db.commit()
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            stats["failed"] += 1
            logger.warning(f"watch-digest flush failed for user {user_id}: {exc}")
            continue

    return stats
