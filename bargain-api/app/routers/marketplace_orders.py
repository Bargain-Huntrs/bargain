"""Marketplace orders — the money path (vision 2026-12-30).

buyer checkout (guest or account) -> Stripe payment -> partner dispatch
(2-business-day SLA) -> delivery confirm-or-timeout -> payout release.

The returns engine lives here too: 30-day any-reason, returnless under the
keep-it threshold, human-review queue above it. Refund in hours, not weeks.

Boost payments are here as well — flat fee, fixed window, no auctions.
"""
import logging
import os
import re
import uuid as uuidlib
from datetime import datetime, timedelta
from typing import Optional

import stripe
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from uuid import UUID

from app.core.config import settings
from app.db.session import get_db
from app.db.models import (
    User, MarketplaceItem, MarketplaceOrder, MarketplaceReturn,
    MarketplaceBoostPayment, SellerPayoutAccount, MarketplacePartner,
)
from app.routers.auth import get_current_user
from app.routers.crm import require_admin
from app.core.rate_limit import rate_limit_or_429
from app.services import stripe_connect, email_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/marketplace", tags=["marketplace-orders"])

STRIPE_KEY = settings.STRIPE_SECRET_KEY or settings.STRIPE_API_KEY
stripe.api_key = STRIPE_KEY

# web base for Stripe redirects — env-driven so staging/prod differ cleanly
WEB_BASE = settings.FRONTEND_URL.rstrip("/")


def _order_payload(order: MarketplaceOrder, viewer_role: str) -> dict:
    """viewer_role: buyer | seller | admin — PII scoping per legal review #7."""
    out = {
        "id": str(order.id),
        "itemId": str(order.item_id),
        "quantity": order.quantity,
        "variantLabel": order.variant_label,
        "itemPrice": float(order.item_price),
        "shippingPrice": float(order.shipping_price),
        "totalPrice": float(order.total_price),
        "status": order.status,
        "carrier": order.carrier,
        "trackingNumber": order.tracking_number,
        "fulfillmentTier": order.fulfillment_tier,
        "paidAt": order.paid_at.isoformat() + "Z" if order.paid_at else None,
        "dispatchDeadline": order.dispatch_deadline.isoformat() + "Z" if order.dispatch_deadline else None,
        "dispatchedAt": order.dispatched_at.isoformat() + "Z" if order.dispatched_at else None,
        "deliveredAt": order.delivered_at.isoformat() + "Z" if order.delivered_at else None,
        "createdAt": order.created_at.isoformat() + "Z" if order.created_at else None,
    }
    if viewer_role in ("seller", "admin"):
        out["buyerEmail"] = order.buyer_email
        out["shippingAddress"] = order.shipping_address
        out["sellerPayoutAmount"] = float(order.seller_payout_amount)
    if viewer_role == "admin":
        out["commissionAmount"] = float(order.commission_amount)
        out["stripeTransferId"] = order.stripe_transfer_id
    return out


def _two_business_days(dt: datetime) -> datetime:
    """Dispatch SLA — 2 business days from payment (vision-grade standard)."""
    added, cur = 0, dt
    while added < 2:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


class CheckoutRequest(BaseModel):
    item_id: str
    quantity: int = Field(1, ge=1, le=99)
    variant_label: Optional[str] = Field(None, max_length=120)
    buyer_email: str = Field(..., max_length=320)
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None

    @field_validator("buyer_email")
    @classmethod
    def _email_ok(cls, v: str) -> str:
        if "@" not in v or len(v) < 5:
            raise ValueError("valid email required")
        return v.strip().lower()


# ─── buyer side ────────────────────────────────────────────────────────────

@router.post("/checkout", status_code=status.HTTP_201_CREATED)
def create_checkout(body: CheckoutRequest, db: Session = Depends(get_db)):
    """Create the order + Stripe checkout session. Guest-friendly — the email
    is the buyer identity for fulfillment; account linkage happens when the
    email matches a user (never blocks the purchase)."""
    if not STRIPE_KEY:
        raise HTTPException(status_code=503, detail="payments not configured")

    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(body.item_id)).first()
    if item is None or item.status != "live":
        raise HTTPException(status_code=404, detail="item not available")
    if (item.sale_format or "buy_now") == "auction":
        raise HTTPException(status_code=422, detail="auction items can't be bought outright — place a bid instead")
    if item.drop_at and item.drop_at > datetime.utcnow():
        raise HTTPException(status_code=425, detail="this find hasn't dropped yet — the countdown is the whole point")

    # variant selection — validated against the listing's declared variants;
    # a variant with its own price overrides the listing price. per-variant
    # stock bookkeeping rides on the overall quantity decrement for now.
    variant_label = (body.variant_label or "").strip() or None
    variant_price = None
    variants = item.variants or []
    if variants:
        if variant_label is None:
            raise HTTPException(status_code=422, detail="this item requires picking a variant")
        match = next((v for v in variants if isinstance(v, dict) and v.get("label") == variant_label), None)
        if match is None:
            raise HTTPException(status_code=422, detail="unknown variant")
        if int(match.get("quantity") or 0) < body.quantity:
            raise HTTPException(status_code=409, detail="that variant is sold out")
        if match.get("price") is not None:
            variant_price = float(match["price"])
    elif variant_label is not None:
        raise HTTPException(status_code=422, detail="this item has no variants")

    # reserve-at-checkout: atomic conditional decrement — two simultaneous
    # buyers cannot both win the last unit. stock restores on expiry/cancel.
    from sqlalchemy import update
    res = db.execute(
        update(MarketplaceItem)
        .where(MarketplaceItem.id == item.id)
        .where(MarketplaceItem.quantity >= body.quantity)
        .values(quantity=MarketplaceItem.quantity - body.quantity)
    )
    if res.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=409, detail="sold out — someone beat you to it")
    db.refresh(item)
    if variant_label and variants:
        updated = []
        for v in variants:
            if isinstance(v, dict) and v.get("label") == variant_label:
                v = dict(v)
                v["quantity"] = max(0, int(v.get("quantity") or 0) - body.quantity)
            updated.append(v)
        item.variants = updated
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(item, "variants")
    db.commit()
    db.refresh(item)

    commission_rate = float(item.commission_rate or settings.MARKETPLACE_COMMISSION_RATE)
    shipping = float(settings.MARKETPLACE_FLAT_SHIPPING)
    item_price = (variant_price if variant_price is not None else float(item.price)) * body.quantity
    total = round(item_price + shipping, 2)
    commission = round(item_price * commission_rate, 2)
    payout = round(total - commission, 2)

    buyer = db.query(User).filter(User.email == body.buyer_email).first()

    order = MarketplaceOrder(
        item_id=item.id,
        variant_label=variant_label,
        seller_id=item.seller_id,
        buyer_user_id=buyer.id if buyer else None,
        buyer_email=body.buyer_email,
        shipping_address={},  # filled by Stripe webhook — collected at checkout
        quantity=body.quantity,
        item_price=item_price,
        shipping_price=shipping,
        total_price=total,
        commission_rate=commission_rate,
        commission_amount=commission,
        seller_payout_amount=payout,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    import os as _os
    tax_kwargs = {}
    if _os.environ.get("STRIPE_TAX_ENABLED", "").lower() in ("1", "true", "yes"):
        tax_kwargs["automatic_tax"] = {"enabled": True}

    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=body.buyer_email,
        line_items=[{
            "price_data": {
                "currency": "usd",
                "unit_amount": int(round(total * 100)),
                "product_data": {
                    "name": item.title[:120],
                    "description": f"Sold by a Bargain Huntrs partner · 30-day returns",
                },
            },
            "quantity": 1,
        }],
        shipping_address_collection={"allowed_countries": ["US"]},
        success_url=body.success_url or f"{WEB_BASE}/marketplace/order/{order.id}?success=1",
        cancel_url=body.cancel_url or f"{WEB_BASE}/marketplace/item/{item.id}?cancelled=1",
        metadata={"order_id": str(order.id), "kind": "marketplace_order"},
        **tax_kwargs,
    )
    order.stripe_checkout_session_id = session.id
    db.commit()
    return {"orderId": str(order.id), "checkoutUrl": session.url}


@router.post("/webhook")
async def marketplace_webhook(request: Request, db: Session = Depends(get_db)):
    """Stripe webhook — payment confirmation flips orders to paid and starts
    the SLA clock. Shares the endpoint-secret with subscriptions; kind-scoped
    by metadata so both webhook handlers ignore foreign events."""
    payload = await request.body()
    sig = request.headers.get("Stripe-Signature", "")
    try:
        wh_secret = settings.STRIPE_MARKETPLACE_WEBHOOK_SECRET or settings.STRIPE_WEBHOOK_SECRET
        stripe.Webhook.construct_event(payload, sig, wh_secret)
    except Exception:
        raise HTTPException(status_code=400, detail="invalid signature")

    # plain-dict semantics — stripe v17 StripeObject dropped .get() (500'd every
    # event; latent since the money path shipped). the payload IS the event.
    import json as _json
    event = _json.loads(payload)
    obj = event["data"]["object"]
    kind = (obj.get("metadata") or {}).get("kind")

    if event["type"] == "checkout.session.completed" and kind == "marketplace_order":
        order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(obj["metadata"]["order_id"])).first()
        if order and order.status == "created":
            now = datetime.utcnow()
            order.status = "paid"
            order.paid_at = now
            order.dispatch_deadline = _two_business_days(now)
            order.stripe_payment_intent_id = obj.get("payment_intent")
            addr = ((obj.get("shipping_details") or {}).get("address") or {})
            order.shipping_address = {
                "name": (obj.get("shipping_details") or {}).get("name"),
                "line1": addr.get("line1"), "line2": addr.get("line2"),
                "city": addr.get("city"), "state": addr.get("state"),
                "postal_code": addr.get("postal_code"),
            }
            # warehouse routing — if the stock physically sits in the warehouse,
            # fulfillment centralizes: inventory decrements, a fulfillment row
            # queues, and the seller never touches a shipping label.
            try:
                from sqlalchemy import text as _sqltext
                inv = db.execute(_sqltext(
                    "SELECT id, quantity FROM warehouse_inventory "
                    "WHERE item_id = :iid AND quantity >= :qty "
                    "ORDER BY quantity DESC LIMIT 1 FOR UPDATE"
                ), {"iid": str(order.item_id), "qty": order.quantity}).mappings().first()
                if inv:
                    db.execute(_sqltext(
                        "UPDATE warehouse_inventory SET quantity = quantity - :qty, updated_at = now() WHERE id = :inv"
                    ), {"qty": order.quantity, "inv": str(inv["id"])})
                    db.execute(_sqltext(
                        "INSERT INTO warehouse_fulfillments (order_id, inventory_id, status) "
                        "VALUES (:oid, :inv, 'queued')"
                    ), {"oid": str(order.id), "inv": str(inv["id"])})
                    logger.info("order %s routed to warehouse fulfillment", order.id)
            except Exception as exc:
                # routing failure must never block payment confirmation — the
                # seller-ship leg is the fallback and the ops queue shows the gap
                logger.warning("warehouse routing probe failed order=%s: %s", order.id, exc)

            # stock was reserved at checkout creation — payment finalizes scarcity
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            if item:
                if item.quantity == 0:
                    item.status = "sold"
                    item.sold_at = now
            db.commit()
            logger.info("order paid order=%s deadline=%s", order.id, order.dispatch_deadline)
            # transactional notifications — fire-and-forget, never block the webhook
            try:
                from app.services import email_service
                title = item.title if item else "your item"
                email_service.send_order_confirmation_buyer(
                    order.buyer_email, str(order.id), title, float(order.total_price))
                if order.seller_id:
                    seller = db.query(User).filter(User.id == order.seller_id).first()
                    if seller and seller.email:
                        email_service.send_new_order_seller(
                            seller.email, str(order.id), title, float(order.seller_payout_amount),
                            order.dispatch_deadline.strftime("%a %b %d"))
            except Exception as exc:
                logger.error("order paid notifications failed order=%s: %s", order.id, exc)

            # prime same-day activation — the moat. doctrine: an upgrade, never
            # a dependency. any failure anywhere in this block = the order simply
            # stays on the standard carrier tier. (spec: docs/PRIME_SAMEDAY_INTEGRATION.md)
            try:
                from app.services import prime_delivery
                if prime_delivery.prime_configured() and order.seller_id:
                    buyer_zip = (order.shipping_address or {}).get("postal_code")
                    if prime_delivery.zip_in_coverage(buyer_zip):
                        partner = db.query(MarketplacePartner).filter(
                            MarketplacePartner.user_id == order.seller_id).first()
                        if partner and partner.pickup_street and prime_delivery.zip_in_coverage(partner.pickup_zip):
                            pickup = f"{partner.pickup_street}, {partner.pickup_city}, {partner.pickup_state} {partner.pickup_zip}"
                            sa = order.shipping_address or {}
                            dropoff = ", ".join(filter(None, [
                                sa.get("line1"), sa.get("city"),
                                f"{sa.get('state') or ''} {sa.get('postal_code') or ''}".strip()]))
                            est = await prime_delivery.estimate_same_day(pickup, dropoff)
                            if est:
                                delivery_id = await prime_delivery.create_delivery(
                                    pickup, dropoff, float(order.item_price),
                                    item.title if item else "marketplace item", str(order.id))
                                if delivery_id:
                                    order.prime_delivery_id = delivery_id
                                    order.fulfillment_tier = "same_day"
                                    db.commit()
                                    logger.info(
                                        "prime same-day ACTIVATED order=%s delivery=%s est=$%.2f",
                                        order.id, delivery_id, est["costUsd"])
            except Exception as exc:
                logger.error("prime same-day attempt failed order=%s: %s — standard tier continues",
                             order.id, exc)

    elif event["type"] == "checkout.session.expired" and kind == "marketplace_order":
        order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(obj["metadata"]["order_id"])).first()
        if order and order.status == "created":
            order.status = "cancelled"
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            if item:
                item.quantity += order.quantity  # release the reservation
            db.commit()
            logger.info("checkout expired order=%s — stock restored", order.id)

    elif event["type"] == "checkout.session.completed" and kind == "marketplace_boost":
        boost = db.query(MarketplaceBoostPayment).filter(
            MarketplaceBoostPayment.stripe_checkout_session_id == obj["id"]).first()
        if boost and boost.status == "created":
            item = db.query(MarketplaceItem).filter(MarketplaceItem.id == boost.item_id).first()
            boost.status = "paid"
            boost.paid_at = datetime.utcnow()
            if item:
                base = item.boosted_until if item.boosted_until and item.boosted_until > datetime.utcnow() else datetime.utcnow()
                item.boosted_until = base + timedelta(hours=boost.boost_hours)
            db.commit()
            logger.info("boost paid item=%s hours=%s", boost.item_id, boost.boost_hours)

    return {"received": True}


@router.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    """Buyer-facing order lookup — status + tracking only, no PII echo.
    Anyone with the order id (emailed at purchase) can track; ids are uuids."""
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(order_id)).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
    out = _order_payload(order, "buyer")
    out["itemTitle"] = item.title if item else None
    out["itemPhotos"] = (item.photos or [])[:1] if item else []
    return out


@router.get("/orders/mine/list")
def my_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Buyer's own order history — account-linked orders plus any guest-checkout
    orders placed under this account's email. The order page itself stays
    id-keyed public; this is the authenticated index into it."""
    rows = (db.query(MarketplaceOrder)
            .filter((MarketplaceOrder.buyer_user_id == current_user.id) |
                    (MarketplaceOrder.buyer_email == current_user.email))
            .order_by(MarketplaceOrder.created_at.desc()).limit(100).all())
    out = []
    for o in rows:
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == o.item_id).first()
        p = _order_payload(o, "buyer")
        p["itemTitle"] = item.title if item else None
        p["itemPhotos"] = (item.photos or [])[:1] if item else []
        out.append(p)
    return {"orders": out}


# ─── seller side ───────────────────────────────────────────────────────────

@router.get("/seller/orders")
def seller_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.seller_id == current_user.id)
            .order_by(MarketplaceOrder.created_at.desc()).limit(100).all())
    return {"orders": [_order_payload(o, "seller") for o in rows]}


class DispatchRequest(BaseModel):
    carrier: str = Field(..., min_length=2, max_length=60)
    tracking_number: str = Field(..., min_length=4, max_length=120)


def _earnings_window(db: Session, seller_id, start: datetime, end: datetime) -> dict:
    """One window of the TikTok-playbook decomposition — net earnings headline,
    honest dollar anatomy underneath. Reads only frozen order economics."""
    counted_states = ("paid", "dispatched", "delivered", "payout_released",
                      "refund_pending", "refunded", "returned")
    rows = (db.query(MarketplaceOrder)
            .filter(MarketplaceOrder.seller_id == seller_id,
                    MarketplaceOrder.paid_at.isnot(None),
                    MarketplaceOrder.paid_at >= start,
                    MarketplaceOrder.paid_at < end,
                    MarketplaceOrder.status.in_(counted_states))
            .all())
    order_ids = [o.id for o in rows]
    returns = []
    if order_ids:
        returns = (db.query(MarketplaceReturn)
                   .filter(MarketplaceReturn.order_id.in_(order_ids),
                           MarketplaceReturn.refund_amount.isnot(None))
                   .all())
    refunded_order_ids = {r.order_id for r in returns}
    refund_total = sum(float(r.refund_amount or 0) for r in returns)

    gross = sum(float(o.total_price) for o in rows)
    live = [o for o in rows if o.id not in refunded_order_ids]
    commission = sum(float(o.commission_amount) for o in live)
    net = sum(float(o.seller_payout_amount) for o in live)

    # boost attribution — exact per-payment windows, not the item's mutable flag
    boosts = (db.query(MarketplaceBoostPayment)
              .filter(MarketplaceBoostPayment.seller_id == seller_id,
                      MarketplaceBoostPayment.status == "paid",
                      MarketplaceBoostPayment.paid_at.isnot(None))
              .all())
    spend_in_window = sum(float(b.amount) for b in boosts if b.paid_at and start <= b.paid_at < end)

    def boost_active_at(item_id, when):
        for b in boosts:
            if b.item_id == item_id and b.paid_at and b.paid_at <= when < b.paid_at + timedelta(hours=b.boost_hours or 72):
                return True
        return False

    boosted_sales = sum(float(o.total_price) for o in rows if boost_active_at(o.item_id, o.paid_at))
    boosted_orders = sum(1 for o in rows if boost_active_at(o.item_id, o.paid_at))
    organic_sales = gross - boosted_sales

    n = len(rows)
    return {
        "start": start.isoformat() + "Z", "end": end.isoformat() + "Z",
        "orderCount": n,
        "grossSales": round(gross, 2),
        "refunds": round(refund_total, 2),
        "netSales": round(gross - refund_total, 2),
        "commission": round(commission, 2),
        "netEarnings": round(net, 2),
        "refundRate": round(len(refunded_order_ids) / n, 4) if n else 0.0,
        "boost": {
            "spend": round(spend_in_window, 2),
            "attributedSales": round(boosted_sales, 2),
            "attributedOrders": boosted_orders,
            "organicSales": round(organic_sales, 2),
            "expenseRatio": round(spend_in_window / boosted_sales, 4) if boosted_sales else None,
        },
    }


@router.get("/seller/earnings")
def seller_earnings(days: int = 30,
                    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The TikTok-playbook earnings decomposition, honest to our model:
    headline is NET EARNINGS — what the seller actually keeps — with the full
    dollar anatomy underneath: gross -> refunds -> net sales -> commission -> net.
    Boost carries expense-ratio ROI per vision (flat fee, never an auction).
    Comparison window is the immediately-preceding same-length period."""
    days = max(1, min(days, 365))
    now = datetime.utcnow()
    start = now - timedelta(days=days)
    prior_start = start - timedelta(days=days)
    current = _earnings_window(db, current_user.id, start, now)
    prior = _earnings_window(db, current_user.id, prior_start, start)

    def delta(cur, pre):
        if pre == 0:
            return None if cur == 0 else 100.0
        return round((cur - pre) / pre * 100, 1)

    current["vsPreceding"] = {
        "netEarningsPct": delta(current["netEarnings"], prior["netEarnings"]),
        "netSalesPct": delta(current["netSales"], prior["netSales"]),
        "grossSalesPct": delta(current["grossSales"], prior["grossSales"]),
        "ordersPct": delta(current["orderCount"], prior["orderCount"]),
    }
    return {"days": days, "current": current, "prior": prior,
            "note": "Boost attribution is per-payment-window exact; commission is net of refunded orders."}


@router.post("/seller/orders/{order_id}/dispatch")
def dispatch_order(order_id: str, body: DispatchRequest,
                   current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(order_id)).first()
    if order is None or order.seller_id != current_user.id:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status != "paid":
        raise HTTPException(status_code=409, detail=f"order is {order.status}, not awaiting dispatch")
    order.status = "dispatched"
    order.dispatched_at = datetime.utcnow()
    order.carrier = body.carrier.strip()
    order.tracking_number = body.tracking_number.strip()
    db.commit()
    try:
        from app.services import email_service
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
        email_service.send_dispatch_buyer(
            order.buyer_email, str(order.id),
            item.title if item else "your order", order.carrier, order.tracking_number)
    except Exception as exc:
        logger.error("dispatch notification failed order=%s: %s", order.id, exc)
    return {"ok": True, "status": order.status}


@router.post("/orders/{order_id}/confirm-delivery")
def confirm_delivery(order_id: str, db: Session = Depends(get_db)):
    """Buyer confirms delivery → delivery timestamp → payout release attempt.
    Timeout path runs in confirm-or-timeout sweep (sla watchdog)."""
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(order_id)).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status != "dispatched":
        raise HTTPException(status_code=409, detail=f"order is {order.status}")
    order.status = "delivered"
    order.delivered_at = datetime.utcnow()
    db.commit()
    # payout does NOT release here. confirm-delivery is unauthenticated by
    # design (guest checkout — the order id is the buyer's only credential),
    # and the seller knows the id too: instant release would let a seller
    # self-confirm their own orders seconds after dispatch and drain payout
    # before any real delivery exists. The sla sweep releases after
    # MARKETPLACE_PAYOUT_HOLD_HOURS — time is the fraud firewall.
    return {"ok": True, "status": order.status, "payoutReleased": False,
            "payoutNote": "Payout releases to the seller after the dispute window"}


# ─── seller payout onboarding ──────────────────────────────────────────────

@router.post("/seller/payouts/onboard")
def onboard_payouts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Start (or resume) Stripe Express onboarding. Returns the hosted URL."""
    if not stripe_connect.stripe_configured():
        raise HTTPException(status_code=503, detail="payments not configured")
    acct = stripe_connect.get_or_create_payout_account(current_user, db)
    stripe_connect.create_connect_account(current_user, acct, db)
    url = stripe_connect.create_onboarding_link(
        acct,
        refresh_url=f"{WEB_BASE}/sell/payouts?refresh=1",
        return_url=f"{WEB_BASE}/sell/payouts?complete=1",
    )
    return {"onboardingUrl": url}


@router.get("/seller/payouts/status")
def payout_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    acct = db.query(SellerPayoutAccount).filter(SellerPayoutAccount.user_id == current_user.id).first()
    if acct is None:
        return {"onboarded": False, "payoutsEnabled": False, "throttled": True, "provenOrders": 0}
    acct = stripe_connect.refresh_account_state(acct, db)
    return {
        "onboarded": acct.onboarding_complete,
        "payoutsEnabled": acct.payouts_enabled,
        "throttled": acct.throttled,
        "provenOrders": acct.proven_orders,
    }


# ─── boost ─────────────────────────────────────────────────────────────────

@router.post("/seller/items/{item_id}/boost", status_code=status.HTTP_201_CREATED)
def create_boost(item_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not STRIPE_KEY:
        raise HTTPException(status_code=503, detail="payments not configured")
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None or item.seller_id != current_user.id:
        raise HTTPException(status_code=404, detail="item not found")
    if item.status != "live":
        raise HTTPException(status_code=409, detail="only live items can be boosted")

    price = float(settings.MARKETPLACE_BOOST_PRICE)
    boost = MarketplaceBoostPayment(
        item_id=item.id, seller_id=current_user.id, amount=price,
        boost_hours=int(settings.MARKETPLACE_BOOST_HOURS),
    )
    db.add(boost)
    db.commit()
    db.refresh(boost)

    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=current_user.email,
        line_items=[{
            "price_data": {
                "currency": "usd",
                "unit_amount": int(round(price * 100)),
                "product_data": {"name": f"Boost: {item.title[:100]}", "description": f"{boost.boost_hours}h featured placement — Sponsored-labeled in feed"},
            },
            "quantity": 1,
        }],
        success_url=f"{WEB_BASE}/sell/listings?boosted=1",
        cancel_url=f"{WEB_BASE}/sell/listings",
        metadata={"kind": "marketplace_boost", "boost_id": str(boost.id)},
    )
    boost.stripe_checkout_session_id = session.id
    db.commit()
    return {"checkoutUrl": session.url}


RETURN_UPLOAD_DIR = os.environ.get("MARKETPLACE_UPLOAD_DIR", os.path.expanduser("~/apps/Bargain/marketplace-photos"))
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024


@router.post("/returns/evidence", status_code=status.HTTP_201_CREATED)
async def upload_return_evidence(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Buyer photo evidence for a return request — condition at return time.
    Same storage + serving path as listing photos (public, immutable) since
    dispute evidence must be linkable in the review queue. Call up to 6x."""
    rate_limit_or_429("marketplace-evidence", f"u:{current_user.id}")
    ctype = (file.content_type or "").lower()
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(ctype)
    if ext is None:
        raise HTTPException(status_code=422, detail="Evidence photos must be JPEG, PNG or WebP")
    data = await file.read()
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=422, detail="Photo too large (8MB max)")
    if len(data) < 1024:
        raise HTTPException(status_code=422, detail="Photo too small — likely not a real image")
    os.makedirs(RETURN_UPLOAD_DIR, exist_ok=True)
    fname = f"evidence-{uuidlib.uuid4().hex[:16]}{ext}"
    with open(os.path.join(RETURN_UPLOAD_DIR, fname), "wb") as fh:
        fh.write(data)
    from app.core.config import settings as _s
    base = (getattr(_s, "API_PUBLIC_BASE", None) or "https://api.bargainhuntrs.com").rstrip("/")
    return {"url": f"{base}/api/v1/marketplace/photos/{fname}"}


# ─── returns engine ────────────────────────────────────────────────────────

VALID_RETURN_REASONS = {
    "not_as_described", "damaged", "wrong_item", "defective", "changed_mind", "other",
}
# seller-fault codes — under ANY policy ruling these allocate cost to the seller;
# buyer-fault codes are the remorse cases the owner's policy ruling governs.
SELLER_FAULT_REASONS = {"not_as_described", "damaged", "wrong_item", "defective"}


class ReturnRequest(BaseModel):
    order_id: str
    reason: Optional[str] = Field(None, max_length=500)
    reason_code: Optional[str] = None
    photo_urls: Optional[list] = Field(None, max_length=6)


@router.post("/returns", status_code=status.HTTP_201_CREATED)
def request_return(body: ReturnRequest, db: Session = Depends(get_db)):
    """30-day any-reason, no exceptions — the trust weapon. Returnless refund
    auto-executes under the keep-it threshold (refund in hours, not weeks);
    over threshold goes to the human-review queue per portfolio rule."""
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(body.order_id)).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status not in ("dispatched", "delivered", "payout_released"):
        raise HTTPException(status_code=409, detail=f"order is {order.status} — not returnable")

    reason_code = (body.reason_code or "").strip() or None
    if reason_code and reason_code not in VALID_RETURN_REASONS:
        raise HTTPException(status_code=422, detail="invalid reason_code")
    photos = []
    if body.photo_urls:
        for u in body.photo_urls[:6]:
            if not isinstance(u, str) or not u.startswith("http"):
                raise HTTPException(status_code=422, detail="photo urls must be https URLs from the upload flow")
            photos.append({"url": u})

    anchor = order.delivered_at or order.dispatched_at
    if anchor and datetime.utcnow() - anchor > timedelta(days=int(settings.MARKETPLACE_RETURN_WINDOW_DAYS)):
        raise HTTPException(status_code=410, detail="return window has passed")

    existing = db.query(MarketplaceReturn).filter(
        MarketplaceReturn.order_id == order.id,
        MarketplaceReturn.status.notin_(["denied"]),
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="return already in progress")

    threshold = float(settings.MARKETPLACE_RETURNLESS_THRESHOLD)
    refund_amount = float(order.total_price)
    ret = MarketplaceReturn(order_id=order.id, reason=(body.reason or "").strip() or None,
                            reason_code=reason_code, photo_urls=photos or None,
                            refund_amount=refund_amount)
    # cost allocation: seller-fault codes always bill the seller (industry-standard
    # allocation — eBay/Amazon both); remorse allocation awaits the owner's policy
    # ruling and stays undecided until the human review assigns it.
    if reason_code in SELLER_FAULT_REASONS:
        ret.return_shipping_paid_by = "seller"
        # the dispute feeds the seller's standing metrics — not-as-described is
        # the trust killer, and the ladder can't judge what it can't see
        if order.seller_id:
            try:
                from app.routers.marketplace import record_dispute
                record_dispute(order.seller_id, db)
            except Exception as exc:
                logger.error("dispute record failed order=%s: %s", order.id, exc)

    if float(order.item_price) <= threshold:
        # returnless — the economics are settled (vision §5). execute now.
        ret.returnless = True
        ret.resolution = "returnless_refund"
        if STRIPE_KEY and order.stripe_payment_intent_id:
            try:
                ret.stripe_refund_id = stripe_connect.refund_order(order, db)
                ret.status = "refunded"
                ret.resolved_at = datetime.utcnow()
                order.status = "refunded"
                try:
                    from app.services import email_service
                    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                    email_service.send_refund_buyer(
                        order.buyer_email, item.title if item else "your item", refund_amount, returnless=True)
                except Exception as exc:
                    logger.error("refund notification failed order=%s: %s", order.id, exc)
            except Exception as exc:
                logger.error("returnless refund failed order=%s: %s — queuing for review", order.id, exc)
                ret.status = "requested"  # human queue picks it up — never silent-fail
        else:
            ret.status = "requested"
    else:
        # over threshold — human-review queue decides return_label vs returnless.
        ret.status = "requested"

    db.add(ret)
    db.commit()
    db.refresh(ret)
    if ret.status == "requested":
        try:
            _item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
            email_service.send_return_requested_ops(
                order.buyer_email, _item.title if _item else "marketplace item",
                reason_code or "other", float(ret.refund_amount or order.total_price))
        except Exception as exc:
            logger.error("return ops notice failed ret=%s: %s", ret.id, exc)
    # the seller hears it too — silence asymmetric to the buyer is how trust dies
    if order.seller_id:
        try:
            _seller = db.query(User).filter(User.id == order.seller_id).first()
            if _seller and _seller.email:
                _item2 = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
                email_service.send_return_opened_seller(
                    _seller.email, _item2.title if _item2 else "your item", reason_code or "other")
        except Exception as exc:
            logger.error("return seller notice failed ret=%s: %s", ret.id, exc)
    return {
        "returnId": str(ret.id),
        "status": ret.status,
        "resolution": ret.resolution,
        "refunded": ret.status == "refunded",
        "message": ("Refund issued — no need to ship anything back."
                    if ret.status == "refunded"
                    else "Return received — a human reviews it within hours."),
    }


@router.get("/returns/{return_id}")
def get_return(return_id: str, db: Session = Depends(get_db)):
    ret = db.query(MarketplaceReturn).filter(MarketplaceReturn.id == UUID(return_id)).first()
    if ret is None:
        raise HTTPException(status_code=404, detail="return not found")
    return {
        "id": str(ret.id),
        "orderId": str(ret.order_id),
        "status": ret.status,
        "resolution": ret.resolution,
        "returnless": ret.returnless,
        "requestedAt": ret.requested_at.isoformat() + "Z" if ret.requested_at else None,
        "resolvedAt": ret.resolved_at.isoformat() + "Z" if ret.resolved_at else None,
    }


# ─── admin returns review — the human queue the policy promises ────────────
# every return over the returnless threshold lands in 'requested' — without this
# surface the buyer waits forever, which is the one failure mode the returns
# engine was explicitly designed against ("never auto-fail silently").
# resolutions execute real money movement: refund through stripe, state machine
# transitions per the model vocabulary, evidence preserved for abuse scoring.

class ReturnResolution(BaseModel):
    action: str = Field(..., pattern="^(refund_returnless|approve_physical|mark_received|deny)$")
    note: Optional[str] = Field(None, max_length=500)
    shipping_paid_by: Optional[str] = Field(None, pattern="^(buyer|seller|platform)$")


def _return_payload(ret, order, item, buyer_note: bool = True) -> dict:
    return {
        "id": str(ret.id),
        "orderId": str(ret.order_id),
        "status": ret.status,
        "resolution": ret.resolution,
        "reasonCode": ret.reason_code,
        "reason": ret.reason,
        "photoUrls": ret.photo_urls or [],
        "returnless": bool(ret.returnless),
        "refundAmount": float(ret.refund_amount) if ret.refund_amount else None,
        "shippingPaidBy": ret.return_shipping_paid_by,
        "requestedAt": ret.requested_at.isoformat() + "Z" if ret.requested_at else None,
        "buyerEmail": order.buyer_email if order else None,
        "sellerId": str(order.seller_id) if order and order.seller_id else None,
        "orderStatus": order.status if order else None,
        "totalPrice": float(order.total_price) if order else None,
        "itemTitle": item.title if item else None,
        "itemPhotos": (item.photos or [])[:1] if item else [],
    }


@router.get("/seller/returns")
def seller_returns(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The seller's persistent surface for returns against their sales — the
    email is a moment, this is the record."""
    rows = (db.query(MarketplaceReturn)
            .join(MarketplaceOrder, MarketplaceOrder.id == MarketplaceReturn.order_id)
            .filter(MarketplaceOrder.seller_id == current_user.id)
            .order_by(MarketplaceReturn.requested_at.desc()).limit(100).all())
    out = []
    for ret in rows:
        order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == ret.order_id).first()
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first() if order else None
        out.append({
            "id": str(ret.id), "orderId": str(ret.order_id),
            "status": ret.status, "resolution": ret.resolution,
            "reasonCode": ret.reason_code, "reason": ret.reason,
            "photoUrls": ret.photo_urls or [],
            "refundAmount": float(ret.refund_amount) if ret.refund_amount else None,
            "shippingPaidBy": ret.return_shipping_paid_by,
            "requestedAt": ret.requested_at.isoformat() + "Z" if ret.requested_at else None,
            "itemTitle": item.title if item else None,
            "itemPhotos": (item.photos or [])[:1] if item else [],
        })
    return {"returns": out}


@router.get("/returns/admin/queue")
def admin_returns_queue(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.query(MarketplaceReturn).filter(
        MarketplaceReturn.status.in_(["requested", "approved", "label_sent", "item_in_transit", "received"])
    ).order_by(MarketplaceReturn.requested_at).limit(200).all()
    out = []
    for ret in rows:
        order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == ret.order_id).first()
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first() if order else None
        out.append(_return_payload(ret, order, item))
    return {"queue": out}


@router.post("/returns/admin/{return_id}/resolve")
def admin_resolve_return(return_id: str, body: ReturnResolution,
                         db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    ret = db.query(MarketplaceReturn).filter(MarketplaceReturn.id == UUID(return_id)).first()
    if ret is None:
        raise HTTPException(status_code=404, detail="return not found")
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == ret.order_id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order missing")
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
    title = item.title if item else "your item"
    now = datetime.utcnow()

    if body.shipping_paid_by:
        ret.return_shipping_paid_by = body.shipping_paid_by

    if body.action == "refund_returnless":
        if ret.stripe_refund_id:
            raise HTTPException(status_code=409, detail="already refunded")
        refund_id = stripe_connect.refund_order(order, db, float(ret.refund_amount) if ret.refund_amount else None)
        if not refund_id:
            raise HTTPException(status_code=502, detail="stripe refund failed — retry, never force-close")
        ret.stripe_refund_id = refund_id
        ret.returnless = True
        ret.resolution = "returnless_refund"
        ret.status = "refunded"
        ret.reviewed_by = admin.id
        ret.reviewed_at = now
        ret.resolved_at = now
        order.status = "refunded"
        db.commit()
        try:
            email_service.send_refund_buyer(order.buyer_email, title,
                float(ret.refund_amount or order.total_price), returnless=True)
        except Exception as exc:
            logger.error("return resolve email failed ret=%s: %s", ret.id, exc)
        return {"ok": True, "status": ret.status, "resolution": ret.resolution}

    if body.action == "approve_physical":
        if ret.status != "requested":
            raise HTTPException(status_code=409, detail=f"return is {ret.status}")
        ret.status = "approved"
        ret.resolution = "return_label"
        ret.reviewed_by = admin.id
        ret.reviewed_at = now
        db.commit()
        try:
            email_service.send_return_approved_buyer(
                order.buyer_email, title,
                (ret.return_shipping_paid_by or "buyer"), body.note)
        except Exception as exc:
            logger.error("return approved email failed ret=%s: %s", ret.id, exc)
        return {"ok": True, "status": ret.status, "resolution": ret.resolution}

    if body.action == "mark_received":
        if ret.status not in ("approved", "label_sent", "item_in_transit"):
            raise HTTPException(status_code=409, detail=f"return is {ret.status} — nothing in transit to receive")
        if ret.stripe_refund_id:
            raise HTTPException(status_code=409, detail="already refunded")
        refund_id = stripe_connect.refund_order(order, db, float(ret.refund_amount) if ret.refund_amount else None)
        if not refund_id:
            raise HTTPException(status_code=502, detail="stripe refund failed — retry, never force-close")
        ret.stripe_refund_id = refund_id
        ret.status = "refunded"
        ret.resolved_at = now
        order.status = "refunded"
        # the item physically returns to the seller's hands — restock if the
        # marketplace listing was consumed by the sale
        if item and item.status == "sold" and not ret.returnless:
            item.status = "live"
            item.sold_at = None
        db.commit()
        try:
            email_service.send_refund_buyer(order.buyer_email, title,
                float(ret.refund_amount or order.total_price), returnless=False)
        except Exception as exc:
            logger.error("received refund email failed ret=%s: %s", ret.id, exc)
        return {"ok": True, "status": ret.status}

    # deny — always with a human note, the buyer is told why
    if not body.note:
        raise HTTPException(status_code=422, detail="denial needs the note — the buyer reads it")
    ret.status = "denied"
    ret.resolution = "denied"
    ret.reviewed_by = admin.id
    ret.reviewed_at = now
    ret.resolved_at = now
    db.commit()
    try:
        email_service.send_return_denied_buyer(order.buyer_email, title, body.note)
    except Exception as exc:
        logger.error("denial email failed ret=%s: %s", ret.id, exc)
    return {"ok": True, "status": ret.status}
