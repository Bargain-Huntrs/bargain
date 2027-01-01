"""Marketplace auctions — the anti-TikTok LIVE format (owner strategy 2026-12-31).

TikTok LIVE auctions are hype-vacuum bidding that dies when the stream ends.
Ours are persistent feed-native auctions where every bid is shown against the
comps oracle — proof instead of hype. Phase 1 needs zero video infrastructure:
the auction lives in the feed as a first-class card.

Anti-sniping: a bid inside the final 2 minutes extends the close by 2 minutes
from that bid — sniping is structurally pointless, so bidding is honest
( eBay's terminal-second sniping is exactly the dysfunction this kills).
"""
import os
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

import stripe
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import MarketplaceBid, MarketplaceItem, MarketplaceOrder, User
from app.db.session import get_db
from app.routers.marketplace import _item_payload  # reuse the public payload shape
from app.routers.auth import get_current_user

router = APIRouter(prefix="/api/v1/marketplace", tags=["marketplace-auctions"])

STRIPE_KEY = settings.STRIPE_SECRET_KEY or os.environ.get("STRIPE_SECRET_KEY", "")
if STRIPE_KEY:
    stripe.api_key = STRIPE_KEY

WEB_BASE = os.environ.get("WEB_BASE_URL", "https://bargainhuntrs.com")

ANTI_SNIPE_WINDOW = timedelta(minutes=5)
PAYMENT_WINDOW_HOURS = 48


def _min_increment(current: float) -> float:
    """$1 floor, 5% of current otherwise — keeps increments meaningful at any
    price point without a lookup table."""
    return round(max(1.0, current * 0.05), 2)


def _auction_state(item: MarketplaceItem, db: Session, viewer_id=None) -> dict:
    top = (db.query(MarketplaceBid)
           .filter(MarketplaceBid.item_id == item.id)
           .order_by(MarketplaceBid.amount.desc(), MarketplaceBid.created_at.asc())
           .first())
    bid_count = db.query(MarketplaceBid).filter(MarketplaceBid.item_id == item.id).count()
    current = float(top.amount) if top else float(item.auction_start_bid or 0)
    now = datetime.utcnow()
    ended = bool(item.auction_end_at and item.auction_end_at <= now)
    state = {
        "saleFormat": item.sale_format,
        "startBid": float(item.auction_start_bid) if item.auction_start_bid else None,
        "currentBid": current if top else None,
        "bidCount": bid_count,
        "endAt": item.auction_end_at.isoformat() + "Z" if item.auction_end_at else None,
        "ended": ended,
        # opening minimum IS the start bid — matches place_bid's floor;
        # after that every raise is current + increment.
        "minNextBid": round(current + _min_increment(current), 2) if (not ended and top) else (round(current, 2) if not ended else None),
        "leaderIsYou": bool(viewer_id and top and str(top.bidder_id) == str(viewer_id)),
    }
    return state


@router.get("/items/{item_id}/auction")
def get_auction(item_id: str, db: Session = Depends(get_db)):
    """Public auction state — the transparency weapon applies to bidding too:
    recent bids are public (bidder display names), never a hype vacuum."""
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None or item.sale_format != "auction":
        raise HTTPException(status_code=404, detail="auction not found")
    state = _auction_state(item, db)
    recent = (db.query(MarketplaceBid)
              .filter(MarketplaceBid.item_id == item.id)
              .order_by(MarketplaceBid.created_at.desc()).limit(15).all())
    out = []
    for b in recent:
        bidder = db.query(User).filter(User.id == b.bidder_id).first()
        name = None
        if bidder is not None:
            name = getattr(bidder, "nickname", None) or (bidder.email.split("@")[0] if bidder.email else "hunter")
        out.append({
            "amount": float(b.amount),
            "at": b.created_at.isoformat() + "Z",
            "bidder": name or "hunter",
            "state": b.state,
        })
    state["recentBids"] = out
    return state


class BidRequest(BaseModel):
    amount: float = Field(..., gt=0)


@router.post("/items/{item_id}/bids", status_code=status.HTTP_201_CREATED)
def place_bid(item_id: str, body: BidRequest,
              current_user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None or item.sale_format != "auction" or item.status != "live":
        raise HTTPException(status_code=404, detail="auction not available")
    if item.drop_at and item.drop_at > datetime.utcnow():
        raise HTTPException(status_code=425, detail="this auction hasn't dropped yet — be there when it does")
    if str(item.seller_id) == str(current_user.id):
        raise HTTPException(status_code=403, detail="you can't bid on your own listing")

    # serial non-payer lockout — a win is a promise. one defaulted payment is
    # a mistake; two is a pattern, and patterns don't get to keep bidding.
    defaults = (db.query(MarketplaceBid)
                .filter(MarketplaceBid.bidder_id == current_user.id,
                        MarketplaceBid.state == "defaulted")
                .count())
    if defaults >= 2:
        raise HTTPException(status_code=403, detail="bidding is locked — unpaid auction wins. talk to support if this looks wrong.")

    now = datetime.utcnow()
    if item.auction_end_at is None:
        raise HTTPException(status_code=409, detail="auction clock hasn't started")
    if item.auction_end_at <= now:
        raise HTTPException(status_code=409, detail="this auction has ended")

    top = (db.query(MarketplaceBid)
           .filter(MarketplaceBid.item_id == item.id)
           .order_by(MarketplaceBid.amount.desc(), MarketplaceBid.created_at.asc())
           .first())
    current = float(top.amount) if top else float(item.auction_start_bid or 0) - _min_increment(float(item.auction_start_bid or 1))
    floor = float(item.auction_start_bid or 0)
    min_bid = max(round(current + _min_increment(current), 2), floor)

    if round(body.amount, 2) < min_bid:
        raise HTTPException(status_code=422, detail=f"minimum bid is ${min_bid:.2f}")

    # mark prior leader outbid — denormalized states keep queries cheap
    if top is not None:
        top.state = "outbid"
        db.add(top)

    bid = MarketplaceBid(item_id=item.id, bidder_id=current_user.id, amount=round(body.amount, 2))
    db.add(bid)

    # anti-snipe: a bid inside the final window extends the close — sniping
    # becomes structurally pointless so early honest bidding is the strategy
    extended = False
    if item.auction_end_at - now <= ANTI_SNIPE_WINDOW:
        item.auction_end_at = now + ANTI_SNIPE_WINDOW
        item.auction_extended_count = int(item.auction_extended_count or 0) + 1
        extended = True
        db.add(item)

    db.commit()
    db.refresh(bid)

    # outbid nudge — the prior leader learns immediately, never at close.
    # fire-and-forget: a dead email pipe never blocks a bid.
    if top is not None and str(top.bidder_id) != str(current_user.id):
        try:
            from app.services import email_service
            prior = db.query(User).filter(User.id == top.bidder_id).first()
            if prior and prior.email:
                email_service.send_outbid_notice(
                    prior.email, item.title, str(item.id), float(bid.amount))
        except Exception:
            pass

    state = _auction_state(item, db, viewer_id=current_user.id)
    state["yourBid"] = float(bid.amount)
    state["extended"] = extended
    return state


@router.get("/bids/mine")
def my_bids(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The buyer-side surface — every auction you're in, leading or not."""
    rows = (db.query(MarketplaceBid)
            .filter(MarketplaceBid.bidder_id == current_user.id)
            .order_by(MarketplaceBid.created_at.desc()).limit(100).all())
    items = {}
    out = []
    for b in rows:
        if str(b.item_id) in items:
            continue  # only the latest bid per item
        item = db.query(MarketplaceItem).filter(MarketplaceItem.id == b.item_id).first()
        if item is None:
            continue
        items[str(b.item_id)] = True
        state = _auction_state(item, db, viewer_id=current_user.id)
        out.append({
            "itemId": str(item.id),
            "title": item.title,
            "photos": (item.photos or [])[:1],
            "yourBid": float(b.amount),
            "yourState": b.state,
            **state,
        })
    return {"bids": out}


@router.post("/orders/{order_id}/pay")
def pay_for_order(order_id: str, db: Session = Depends(get_db)):
    """Checkout session for an EXISTING unpaid order — the auction-winner
    payment path (and a general rescue for any abandoned checkout)."""
    if not STRIPE_KEY:
        raise HTTPException(status_code=503, detail="payments not configured")
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == UUID(order_id)).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status != "created":
        raise HTTPException(status_code=409, detail="order already paid or closed")
    if order.payment_deadline and order.payment_deadline <= datetime.utcnow():
        raise HTTPException(status_code=410, detail="payment window expired")

    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == order.item_id).first()
    tax_kwargs = {}
    if os.environ.get("STRIPE_TAX_ENABLED", "").lower() in ("1", "true", "yes"):
        tax_kwargs["automatic_tax"] = {"enabled": True}

    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=order.buyer_email,
        line_items=[{
            "price_data": {
                "currency": "usd",
                "unit_amount": int(round(float(order.total_price) * 100)),
                "product_data": {
                    "name": (item.title[:120] if item else "auction win"),
                    "description": "Auction win · Sold by a Bargain Huntrs partner · 30-day returns",
                },
            },
            "quantity": 1,
        }],
        shipping_address_collection={"allowed_countries": ["US"]},
        success_url=f"{WEB_BASE}/marketplace/order/{order.id}?success=1",
        cancel_url=f"{WEB_BASE}/marketplace/item/{item.id if item else ''}?cancelled=1",
        metadata={"order_id": str(order.id), "kind": "marketplace_order"},
        **tax_kwargs,
    )
    order.stripe_checkout_session_id = session.id
    db.commit()
    return {"orderId": str(order.id), "checkoutUrl": session.url}
