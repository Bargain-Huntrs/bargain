#!/usr/bin/env python3
"""Marketplace SLA watchdog — vision §7 trust machinery, automated.

Two sweep jobs in one pass (both cheap, both time-based only):

1. DELIVERY TIMEOUT: orders dispatched longer than MARKETPLACE_DELIVERY_TIMEOUT_DAYS
   with no buyer confirmation are auto-confirmed delivered and payout release
   is attempted. The confirm-or-timeout window is how payouts ever finalize
   when buyers never click anything (most don't).

2. SLA BREACH DETECTION: paid orders past their dispatch_deadline that never
   dispatched are flagged in logs for the exception queue — fix-before-strike
   means the partner gets told first, but the breach must be VISIBLE first.
   (v1: detection + log. cancellation/strike automation lands after the
   first real breach teaches us the shape of failures.)

Run: python3 scripts/marketplace_sla_sweep.py [--dry-run]
Cron: hourly — rows are few, the clock is everything.
"""
import argparse
import logging
import sys
from datetime import datetime, timedelta

sys.path.insert(0, ".")

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.models import MarketplaceOrder

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("marketplace-sla")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        now = datetime.utcnow()
        timeout_days = int(settings.MARKETPLACE_DELIVERY_TIMEOUT_DAYS)

        # ── 1. delivery timeout → auto-confirm → payout release ──────────
        stale_cutoff = now - timedelta(days=timeout_days)
        stale = (
            db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.status == "dispatched")
            .filter(MarketplaceOrder.dispatched_at < stale_cutoff)
            .all()
        )
        released, release_failed = 0, 0
        for order in stale:
            logger.info("timeout-confirm order=%s dispatched=%s", order.id, order.dispatched_at)
            if args.dry_run:
                continue
            order.status = "delivered"
            order.delivered_at = now
            db.commit()
            # no inline release — the unified hold pass below releases after
            # MARKETPLACE_PAYOUT_HOLD_HOURS for timeout-confirmed and
            # buyer-confirmed orders alike. time is the fraud firewall.

        # ── 1a. payout release after the dispute hold ─────────────────────
        # every delivered order — buyer-confirmed or timeout-confirmed —
        # releases only after MARKETPLACE_PAYOUT_HOLD_HOURS past delivery.
        # confirm-delivery is unauthenticated by design (guest checkout),
        # so instant release would be a self-confirm fraud vector; the hold
        # is what makes "prove yourself on a small shelf" mean something.
        hold_hours = int(getattr(settings, "MARKETPLACE_PAYOUT_HOLD_HOURS", 48))
        hold_cutoff = now - timedelta(hours=hold_hours)
        deliverable = (
            db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.status == "delivered")
            .filter(MarketplaceOrder.delivered_at < hold_cutoff)
            .filter(MarketplaceOrder.stripe_transfer_id.is_(None))
            .all()
        )
        for order in deliverable:
            if args.dry_run:
                logger.info("would release payout order=%s delivered=%s", order.id, order.delivered_at)
                continue
            try:
                from app.services import stripe_connect
                if stripe_connect.stripe_configured():
                    transfer = stripe_connect.release_payout(order, db)
                    if transfer:
                        released += 1
                        try:
                            from app.db.models import MarketplaceItem, User
                            from app.services import email_service
                            seller = db.query(User).filter(User.id == order.seller_id).first()
                            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                            if seller and seller.email:
                                email_service.send_payout_released_seller(
                                    seller.email, item.title if item else "your item",
                                    float(order.seller_payout_amount))
                        except Exception as exc:
                            logger.error("payout notification failed order=%s: %s", order.id, exc)
                    else:
                        release_failed += 1
            except Exception as exc:
                release_failed += 1
                logger.error("payout release failed order=%s: %s", order.id, exc)

        # ── 1b. abandoned checkouts — release reservations after 24h ─────
        # Stripe sessions expire at 24h and fire checkout.session.expired,
        # but events can be lost; this is the backstop that guarantees
        # reserved stock always returns to the feed.
        abandoned_cutoff = now - timedelta(hours=24)
        abandoned = (
            db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.status == "created")
            .filter(MarketplaceOrder.created_at < abandoned_cutoff)
            .all()
        )
        for order in abandoned:
            logger.info("abandoned checkout order=%s — releasing reservation", order.id)
            if args.dry_run:
                continue
            order.status = "cancelled"
            try:
                from app.db.models import MarketplaceItem
                item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                if item:
                    item.quantity += order.quantity
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.error("reservation release failed order=%s: %s", order.id, exc)

        # ── 2. SLA breach detection — visibility before strikes ──────────
        breached = (
            db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.status == "paid")
            .filter(MarketplaceOrder.dispatch_deadline < now)
            .all()
        )
        for order in breached:
            hours_late = (now - order.dispatch_deadline).total_seconds() / 3600
            logger.warning(
                "SLA BREACH order=%s seller=%s deadline=%s hours_late=%.1f — exception queue",
                order.id, order.seller_id, order.dispatch_deadline, hours_late,
            )

        logger.info(
            "sweep complete: timeout_confirmed=%d payouts_released=%d payout_failures=%d sla_breaches=%d abandoned_cancelled=%d%s",
            len(stale), released, release_failed, len(breached), len(abandoned),
            " (dry-run)" if args.dry_run else "",
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
