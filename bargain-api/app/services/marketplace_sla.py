"""Marketplace SLA sweep — the watchdog the order state machine references.

Two enforcement passes, hourly:

1. Delivery timeout -> auto-complete. An order in 'dispatched' long past the
   delivery window means the buyer got their stuff and never tapped confirm
   (or the package is lost and the buyer is asleep — either way the seller
   cannot wait forever). Auto-complete closes the order and releases the
   payout; the 30-day return guarantee survives completion, so the buyer is
   never actually harmed.

2. Ship-default -> cancel + full refund. An order in 'paid' past the dispatch
   deadline plus grace means the seller failed the one hard rule of the
   platform. The buyer gets their money back automatically — never waits,
   never asks — and the cancellation lands in the seller's metrics, which is
   how the standing ladder learns.

Everything here is fire-and-forget per order: one order's failure never
blocks the sweep of the rest.
"""
import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models import MarketplaceOrder, MarketplaceItem, User
from app.services import stripe_connect, email_service

logger = logging.getLogger(__name__)

# tunables — owner-adjustable in one place
DELIVERY_TIMEOUT_DAYS = 14   # dispatched -> auto-complete after this
SHIP_GRACE_DAYS = 2          # deadline + this -> ship-default cancel


def sweep_marketplace_sla(db: Session) -> dict:
    stats = {"auto_completed": 0, "ship_defaults": 0, "errors": 0}
    now = datetime.utcnow()

    # ── pass 1: delivery timeout → auto-complete + payout ──────────────────
    cutoff = now - timedelta(days=DELIVERY_TIMEOUT_DAYS)
    stale = db.query(MarketplaceOrder).filter(
        MarketplaceOrder.status == "dispatched",
        MarketplaceOrder.dispatched_at < cutoff,
    ).all()
    for order in stale:
        try:
            order.status = "delivered"
            order.delivered_at = now
            db.commit()
            transfer = None
            if stripe_connect.stripe_configured():
                try:
                    transfer = stripe_connect.release_payout(order, db)
                except Exception as exc:
                    logger.error("sla payout release failed order=%s: %s", order.id, exc)
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            title = item.title if item else "your item"
            try:
                email_service.send_order_auto_completed_buyer(order.buyer_email, str(order.id), title)
            except Exception as exc:
                logger.error("sla auto-complete buyer email failed order=%s: %s", order.id, exc)
            if transfer and order.seller_id:
                try:
                    seller = db.query(User).filter(User.id == order.seller_id).first()
                    if seller and seller.email:
                        email_service.send_payout_released_seller(
                            seller.email, title, float(order.seller_payout_amount))
                except Exception as exc:
                    logger.error("sla payout seller email failed order=%s: %s", order.id, exc)
            stats["auto_completed"] += 1
            logger.info("sla auto-completed order=%s payout=%s", order.id, bool(transfer))
        except Exception as exc:
            stats["errors"] += 1
            logger.error("sla auto-complete failed order=%s: %s", order.id, exc)
            db.rollback()

    # ── pass 2: ship-default → cancel + full refund ────────────────────────
    default_cutoff = now - timedelta(days=SHIP_GRACE_DAYS)
    unshipped = db.query(MarketplaceOrder).filter(
        MarketplaceOrder.status == "paid",
        MarketplaceOrder.dispatch_deadline < default_cutoff,
    ).all()
    for order in unshipped:
        try:
            refunded = None
            if stripe_connect.stripe_configured() and order.stripe_payment_intent_id:
                refunded = stripe_connect.refund_order(order, db)
            if not refunded:
                # can't refund automatically — never silently cancel; human queue
                logger.error("sla ship-default refund failed order=%s — leaving for human review", order.id)
                stats["errors"] += 1
                continue
            order.status = "cancelled"
            db.commit()
            # restock — the item never left the seller's hands
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            if item and item.status == "sold":
                item.status = "live"
                item.sold_at = None
                db.commit()
            title = item.title if item else "your item"
            try:
                email_service.send_ship_default_cancel_buyer(
                    order.buyer_email, title, float(order.total_price))
            except Exception as exc:
                logger.error("sla default buyer email failed order=%s: %s", order.id, exc)
            if order.seller_id:
                try:
                    seller = db.query(User).filter(User.id == order.seller_id).first()
                    if seller and seller.email:
                        email_service.send_ship_default_notice_seller(seller.email, title)
                except Exception as exc:
                    logger.error("sla default seller email failed order=%s: %s", order.id, exc)
            stats["ship_defaults"] += 1
            logger.info("sla ship-default cancel order=%s", order.id)
        except Exception as exc:
            stats["errors"] += 1
            logger.error("sla ship-default failed order=%s: %s", order.id, exc)
            db.rollback()

    return stats
