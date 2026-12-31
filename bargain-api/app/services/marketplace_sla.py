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
try:
    from app.core.config import settings as _settings
    HOLD_HOURS = int(getattr(_settings, "MARKETPLACE_PAYOUT_HOLD_HOURS", 48) or 48)
except Exception:
    HOLD_HOURS = 48


def _ensure_nudge_columns(db: Session) -> None:
    from sqlalchemy import text as _t
    db.execute(_t("ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS ship_reminder_sent_at TIMESTAMP"))
    db.execute(_t("ALTER TABLE marketplace_orders ADD COLUMN IF NOT EXISTS delivery_checkin_sent_at TIMESTAMP"))
    db.commit()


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
            # payout does NOT release here — the dispute hold applies to
            # auto-completed orders exactly as to buyer-confirmed ones, or the
            # fraud vector just moves house. pass 2 releases after the hold.
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            title = item.title if item else "your item"
            try:
                email_service.send_order_auto_completed_buyer(order.buyer_email, str(order.id), title)
            except Exception as exc:
                logger.error("sla auto-complete buyer email failed order=%s: %s", order.id, exc)
            stats["auto_completed"] += 1
            logger.info("sla auto-completed order=%s — payout holds %sh", order.id, HOLD_HOURS)
        except Exception as exc:
            stats["errors"] += 1
            logger.error("sla auto-complete failed order=%s: %s", order.id, exc)
            db.rollback()

    # ── pass 2: dispute hold elapsed → release payout ──────────────────────
    # delivered (by buyer tap OR auto-complete) + hold window survived with no
    # return opened = genuinely proven. this is the ONLY payout release path —
    # confirm-delivery deliberately releases nothing (seller self-confirm fraud
    # vector, fc981cc); time is the firewall.
    hold_cutoff = now - timedelta(hours=HOLD_HOURS)
    releasable = db.query(MarketplaceOrder).filter(
        MarketplaceOrder.status == "delivered",
        MarketplaceOrder.delivered_at < hold_cutoff,
    ).all()
    stats["payouts_released"] = 0
    for order in releasable:
        try:
            # a return open on the order freezes the release — human review decides
            from sqlalchemy import text as _t
            open_return = db.execute(_t(
                "SELECT 1 FROM marketplace_returns WHERE order_id = :oid AND status IN ('requested','approved','in_transit') LIMIT 1"
            ), {"oid": str(order.id)}).first() if order.id else None
            if open_return:
                continue
            transfer = None
            if stripe_connect.stripe_configured():
                transfer = stripe_connect.release_payout(order, db)
            if not transfer:
                continue  # not onboarded yet or stripe down — next sweep retries
            # proven at LAST: delivered + hold survived undisputed. the tier
            # graduation machinery keys off this counter — nothing else feeds it
            try:
                from app.routers.marketplace import record_proven_order
                if order.seller_id:
                    record_proven_order(order.seller_id, db)
                    db.commit()
            except Exception as exc:
                logger.error("proven-order record failed order=%s: %s", order.id, exc)
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            if order.seller_id:
                try:
                    seller = db.query(User).filter(User.id == order.seller_id).first()
                    if seller and seller.email:
                        email_service.send_payout_released_seller(
                            seller.email, item.title if item else "your item", float(order.seller_payout_amount))
                except Exception as exc:
                    logger.error("payout seller email failed order=%s: %s", order.id, exc)
            stats["payouts_released"] += 1
            logger.info("sla payout released order=%s after %sh hold", order.id, HOLD_HOURS)
        except Exception as exc:
            stats["errors"] += 1
            logger.error("sla payout pass failed order=%s: %s", order.id, exc)
            db.rollback()

    # ── pass 3: ship-default → cancel + full refund ────────────────────────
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

    # ── pass 4: lifecycle nudges — cheap emails that save sales and surface problems ──
    try:
        from sqlalchemy import text as _t
        _ensure_nudge_columns(db)
        # 4a: deadline within ~20h, no reminder yet — the nudge that saves both
        # the sale and the seller's ship-on-time rate
        rows = db.execute(_t("""
            SELECT id::text AS id, seller_id::text AS seller_id, item_id::text AS item_id,
                   dispatch_deadline, buyer_email
            FROM marketplace_orders
            WHERE status = 'paid' AND ship_reminder_sent_at IS NULL
              AND dispatch_deadline IS NOT NULL
              AND dispatch_deadline < now() + interval '20 hours'
            LIMIT 50
        """)).mappings().all()
        for r in rows:
            try:
                seller = db.query(User).filter(User.id == r["seller_id"]).first()
                item = db.query(MarketplaceItem).filter(MarketplaceItem.id == r["item_id"]).first()
                if seller and seller.email:
                    email_service.send_ship_reminder_seller(
                        seller.email, item.title if item else "your sale",
                        r["dispatch_deadline"].strftime("%a %b %d"))
                    db.execute(_t("UPDATE marketplace_orders SET ship_reminder_sent_at = now() WHERE id = :oid"),
                               {"oid": r["id"]})
                    db.commit()
                    stats["ship_reminders"] = stats.get("ship_reminders", 0) + 1
            except Exception as exc:
                logger.error("ship reminder failed order=%s: %s", r["id"], exc)
        # 4b: dispatched 5+ days, buyer never confirmed, no check-in yet —
        # confirm rate is payout velocity; silence helps nobody
        rows = db.execute(_t("""
            SELECT id::text AS id, item_id::text AS item_id, buyer_email
            FROM marketplace_orders
            WHERE status = 'dispatched' AND delivery_checkin_sent_at IS NULL
              AND dispatched_at < now() - interval '5 days'
            LIMIT 50
        """)).mappings().all()
        for r in rows:
            try:
                item = db.query(MarketplaceItem).filter(MarketplaceItem.id == r["item_id"]).first()
                email_service.send_delivery_checkin_buyer(
                    r["buyer_email"], r["id"], item.title if item else "your order")
                db.execute(_t("UPDATE marketplace_orders SET delivery_checkin_sent_at = now() WHERE id = :oid"),
                           {"oid": r["id"]})
                db.commit()
                stats["delivery_checkins"] = stats.get("delivery_checkins", 0) + 1
            except Exception as exc:
                logger.error("delivery checkin failed order=%s: %s", r["id"], exc)
    except Exception as exc:
        logger.error("nudge pass error: %s", exc)

    # ── pass 5: auction close — the winner becomes an order ────────────────
    # a live auction past its end_at closes here. highest bid wins; the order
    # is created UNPAID with a 48h payment window and both sides emailed.
    # zero bids = quiet return to draft — never a silent dead-end for sellers.
    try:
        from app.db.models import MarketplaceBid
        expired = db.query(MarketplaceItem).filter(
            MarketplaceItem.sale_format == "auction",
            MarketplaceItem.status == "live",
            MarketplaceItem.auction_end_at.isnot(None),
            MarketplaceItem.auction_end_at < now,
        ).limit(50).all()
        for item in expired:
            try:
                winning = (db.query(MarketplaceBid)
                           .filter(MarketplaceBid.item_id == item.id)
                           .order_by(MarketplaceBid.amount.desc(), MarketplaceBid.created_at.asc())
                           .first())
                if winning is None:
                    item.status = "draft"
                    item.status_note = "auction ended with no bids — relist whenever you're ready"
                    db.commit()
                    if item.seller_id:
                        seller = db.query(User).filter(User.id == item.seller_id).first()
                        if seller and seller.email:
                            try:
                                email_service.send_auction_no_bids_seller(seller.email, item.title)
                            except Exception as exc:
                                logger.error("auction no-bids email failed item=%s: %s", item.id, exc)
                    stats["auctions_closed_unsold"] = stats.get("auctions_closed_unsold", 0) + 1
                    continue

                winner = db.query(User).filter(User.id == winning.bidder_id).first()
                if winner is None or not winner.email:
                    item.status = "draft"
                    item.status_note = "auction winner account missing — relist"
                    db.commit()
                    continue

                winning.state = "won"
                for b in db.query(MarketplaceBid).filter(
                        MarketplaceBid.item_id == item.id, MarketplaceBid.id != winning.id).all():
                    b.state = "lost"
                    db.add(b)
                db.add(winning)

                commission_rate = float(item.commission_rate or 0.10)
                from app.core.config import settings as _s
                shipping = float(getattr(_s, "MARKETPLACE_FLAT_SHIPPING", 0) or 0)
                item_price = float(winning.amount)
                total = round(item_price + shipping, 2)
                commission = round(item_price * commission_rate, 2)
                payout = round(total - commission, 2)

                order = MarketplaceOrder(
                    item_id=item.id,
                    seller_id=item.seller_id,
                    buyer_user_id=winner.id,
                    buyer_email=winner.email,
                    shipping_address={},
                    quantity=1,
                    item_price=item_price,
                    shipping_price=shipping,
                    total_price=total,
                    commission_rate=commission_rate,
                    commission_amount=commission,
                    seller_payout_amount=payout,
                    origin="auction",
                    payment_deadline=now + timedelta(hours=48),
                )
                db.add(order)
                item.status = "sold"
                item.sold_at = now
                db.add(item)
                db.commit()
                db.refresh(order)
                try:
                    email_service.send_auction_won_buyer(
                        winner.email, item.title, item_price, str(order.id))
                except Exception as exc:
                    logger.error("auction win buyer email failed order=%s: %s", order.id, exc)
                if item.seller_id:
                    seller = db.query(User).filter(User.id == item.seller_id).first()
                    if seller and seller.email:
                        try:
                            email_service.send_auction_sold_seller(seller.email, item.title, item_price)
                        except Exception as exc:
                            logger.error("auction sold seller email failed order=%s: %s", order.id, exc)
                stats["auctions_closed_sold"] = stats.get("auctions_closed_sold", 0) + 1
                logger.info("auction closed item=%s winner=%s amount=%s order=%s",
                            item.id, winner.id, item_price, order.id)
            except Exception as exc:
                stats["errors"] += 1
                logger.error("auction close failed item=%s: %s", item.id, exc)
                db.rollback()
    except Exception as exc:
        logger.error("auction close pass error: %s", exc)

    # ── pass 6: unpaid auction wins — 48h means 48h ────────────────────────
    # winner never paid: cancel the order, item back to draft for relist.
    # the payment window is the anti-flake enforcement that makes bids real.
    try:
        stale_wins = db.query(MarketplaceOrder).filter(
            MarketplaceOrder.origin == "auction",
            MarketplaceOrder.status == "created",
            MarketplaceOrder.payment_deadline.isnot(None),
            MarketplaceOrder.payment_deadline < now,
        ).limit(50).all()
        for order in stale_wins:
            try:
                order.status = "cancelled"
                db.commit()
                item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                if item:
                    item.status = "draft"
                    item.status_note = "auction winner never paid — relist whenever you're ready"
                    db.commit()
                    if item.seller_id:
                        seller = db.query(User).filter(User.id == item.seller_id).first()
                        if seller and seller.email:
                            try:
                                email_service.send_auction_flake_seller(seller.email, item.title)
                            except Exception as exc:
                                logger.error("auction flake seller email failed order=%s: %s", order.id, exc)
                stats["auction_flakes"] = stats.get("auction_flakes", 0) + 1
                logger.info("auction win expired unpaid order=%s", order.id)
            except Exception as exc:
                stats["errors"] += 1
                logger.error("auction flake sweep failed order=%s: %s", order.id, exc)
                db.rollback()
    except Exception as exc:
        logger.error("auction flake pass error: %s", exc)

    return stats
