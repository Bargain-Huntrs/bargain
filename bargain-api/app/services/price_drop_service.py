"""Price-drop detection + batched alert delivery for watched deals.

Flow
----
1. Ingestion refresh sites call ``note_price_change(db, deal_id, old, new)``
   when an existing deal's buy_price is updated. If the price dropped,
   matching watches (any-drop or target hit) get a pending
   PriceDropNotification row. The call NEVER raises — a notification bug
   must not be able to break a feed sync.
2. The scheduler's flush loop calls ``flush_price_drop_emails(db)`` every
   15 minutes. Pending rows are batched into ONE email per user, and a user
   receives at most one price-drop email per DEBOUNCE_HOURS window — rows
   that arrive while debounced ride the next window's batch.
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
    from app.db.models import PriceDropNotification

    cutoff = now - timedelta(hours=DEBOUNCE_HOURS)
    recent = (
        db.query(PriceDropNotification)
        .filter(
            PriceDropNotification.user_id == user_id,
            PriceDropNotification.status == "sent",
            PriceDropNotification.sent_at != None,  # noqa: E711
            PriceDropNotification.sent_at >= cutoff,
        )
        .first()
    )
    return recent is not None


def flush_price_drop_emails(db) -> dict:
    """Send batched price-drop emails for users with pending rows.

    Max one email per user per DEBOUNCE_HOURS; debounced users keep their
    rows pending for the next window. Per-user failure isolation — one bad
    send never blocks the others.
    """
    from app.db.models import ArbitrageDeal, PriceDropNotification, User
    from app.services.email_service import send_price_drop_alert_email

    stats = {"users": 0, "sent": 0, "debounced": 0, "failed": 0, "rows_sent": 0}
    now = datetime.utcnow()

    user_ids = [
        row[0]
        for row in db.query(PriceDropNotification.user_id)
        .filter(PriceDropNotification.status == "pending")
        .distinct()
        .all()
    ]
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

            rows = (
                db.query(PriceDropNotification)
                .filter(
                    PriceDropNotification.user_id == user_id,
                    PriceDropNotification.status == "pending",
                )
                .order_by(PriceDropNotification.created_at.asc())
                .limit(MAX_DROPS_PER_EMAIL)
                .all()
            )
            if not rows:
                continue

            drops = []
            for row in rows:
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

            sendable = [r for r in rows if r.status == "pending"]
            if not drops:
                db.commit()
                continue

            ok = send_price_drop_alert_email(user.email, drops, first_name=user.first_name)
            if ok:
                for row in sendable:
                    row.status = "sent"
                    row.sent_at = now
                stats["sent"] += 1
                stats["rows_sent"] += len(sendable)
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
            logger.warning(f"price-drop flush failed for user {user_id}: {exc}")
            continue

    return stats
