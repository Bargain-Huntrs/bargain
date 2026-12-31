"""Seller standing engine — grades, ratings, and the enforcement ladder.

Owner directive 2026-12-31: sellers are rated, ship by deadline under a timer,
maintain grades monthly/quarterly, and policy violation means termination.

Design:
- seller_ratings: buyers rate after delivery — 1-5 plus optional text, one per
  order. Ratings are the public reputation surface on profiles
- metrics: computed live from marketplace_orders (ship-on-time rate, cancel
  rate) + ratings (average, count) + disputes (partner row). No denormalized
  statistics table in v1 — order volume won't justify it for a long time,
  and live computation can never drift from truth
- the ladder: good -> warning -> throttled -> suspended -> terminated.
  'throttled' is the elegant enforcement lever — the feed algorithm already
  ranks; a throttled seller's items take a distribution penalty, which is
  correction pressure without taking their income to zero overnight
- policy violations (counterfeit, prohibited, off-platform solicitation)
  skip the ladder straight to termination — set by admin action, not metrics

Thresholds are module constants — the owner is still ruling on exact policy
numbers; tuning them is a one-line change, not a refactor.
"""
import uuid as uuidlib
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text as sqltext
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import User, MarketplacePartner, MarketplaceOrder
from app.routers.auth import get_current_user
from app.routers.crm import require_admin
from app.core.rate_limit import rate_limit_or_429

import logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/marketplace", tags=["marketplace-standing"])

# the ladder thresholds — owner tunables, evaluated monthly
GRADE_THRESHOLDS = {
    "ship_on_time_min": 0.95,   # fraction dispatched before deadline
    "inad_max": 0.02,           # not-as-described disputes per order
    "rating_min": 4.0,          # average buyer rating
    "min_orders_for_grading": 3  # below this, too little data to judge
}

# feed distribution penalty per standing grade — throttled sellers still sell,
# but the algorithm stops carrying them. termination removes everything.
FEED_PENALTY = {"good": 0.0, "warning": 5.0, "throttled": 30.0, "suspended": 10**6, "terminated": 10**6}


def _ensure_ratings_table(db: Session) -> None:
    db.execute(sqltext("""
        CREATE TABLE IF NOT EXISTS seller_ratings (
            id UUID PRIMARY KEY,
            order_id UUID NOT NULL REFERENCES marketplace_orders(id),
            seller_id UUID NOT NULL REFERENCES users(id),
            buyer_key VARCHAR(120) NOT NULL,
            stars INTEGER NOT NULL,
            body TEXT,
            created_at TIMESTAMP NOT NULL DEFAULT NOW()
        )
    """))
    db.execute(sqltext("CREATE UNIQUE INDEX IF NOT EXISTS ux_seller_ratings_order ON seller_ratings (order_id)"))
    db.execute(sqltext("CREATE INDEX IF NOT EXISTS ix_seller_ratings_seller ON seller_ratings (seller_id)"))
    db.commit()


def compute_seller_metrics(db: Session, seller_id) -> dict:
    """Live metrics from truth — the order ledger and the ratings table."""
    sid = str(seller_id)
    rows = db.execute(sqltext("""
        SELECT status, paid_at, dispatch_deadline, dispatched_at
        FROM marketplace_orders WHERE seller_id = :sid AND status != 'created'
    """), {"sid": sid}).mappings().all()

    total = len(rows)
    dispatched = [r for r in rows if r["dispatched_at"]]
    on_time = [r for r in dispatched if r["dispatch_deadline"] and r["dispatched_at"] <= r["dispatch_deadline"]]
    cancelled = [r for r in rows if r["status"] == "cancelled"]

    _ensure_ratings_table(db)
    agg = db.execute(sqltext("""
        SELECT COUNT(*) AS n, AVG(stars) AS avg_stars FROM seller_ratings WHERE seller_id = :sid
    """), {"sid": sid}).mappings().first()

    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == seller_id).first()
    disputes = partner.dispute_count if partner else 0

    return {
        "orders": total,
        "dispatched": len(dispatched),
        "shipOnTimeRate": (len(on_time) / len(dispatched)) if dispatched else None,
        "cancelRate": (len(cancelled) / total) if total else None,
        "inadRate": (disputes / total) if total else None,
        "ratingAvg": round(float(agg["avg_stars"]), 2) if agg and agg["avg_stars"] else None,
        "ratingCount": agg["n"] if agg else 0,
        "disputes": disputes,
    }


def grade_for_metrics(m: dict) -> str:
    """The monthly ladder rung, computed from metrics. Insufficient data is
    'good' — new sellers get the benefit of the doubt while probation velocity
    caps (already in the partner tier machinery) do the protecting."""
    if m["orders"] < GRADE_THRESHOLDS["min_orders_for_grading"]:
        return "good"
    fails = 0
    if m["shipOnTimeRate"] is not None and m["shipOnTimeRate"] < GRADE_THRESHOLDS["ship_on_time_min"]:
        fails += 1
    if m["inadRate"] is not None and m["inadRate"] > GRADE_THRESHOLDS["inad_max"]:
        fails += 2  # INAD is the trust killer — weighted double
    if m["ratingAvg"] is not None and m["ratingCount"] >= 3 and m["ratingAvg"] < GRADE_THRESHOLDS["rating_min"]:
        fails += 1
    if fails == 0:
        return "good"
    if fails == 1:
        return "warning"
    return "throttled"


@router.get("/seller/standing")
async def seller_standing(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The seller's own report card — full transparency is the fix-before-
    strike doctrine applied to metrics: they see exactly what we measure,
    where they stand, and what the timer is."""
    metrics = compute_seller_metrics(db, current_user.id)
    grade = grade_for_metrics(metrics)
    # standing override (admin-set termination/suspension) outranks metrics
    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == current_user.id).first()
    override = None
    if partner and partner.status == "suspended":
        override = "suspended"
    standing = override or grade
    return {
        "standing": standing,
        "metricsGrade": grade,
        "metrics": metrics,
        "thresholds": GRADE_THRESHOLDS,
        "feedPenalty": FEED_PENALTY.get(standing, 0.0),
    }


class RatingIn(BaseModel):
    order_id: str = Field(..., min_length=8, max_length=64)
    stars: int = Field(..., ge=1, le=5)
    body: Optional[str] = Field(None, max_length=1000)


@router.post("/ratings", status_code=status.HTTP_201_CREATED)
async def rate_seller(
    payload: RatingIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Buyer rates the seller on a delivered order — one rating per order,
    only after delivery, only the actual buyer. Delivery-gating is the
    anti-review-bombing mechanism."""
    rate_limit_or_429("feed-comment", f"u:{current_user.id}")
    _ensure_ratings_table(db)
    order = db.query(MarketplaceOrder).filter(MarketplaceOrder.id == payload.order_id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if str(order.buyer_user_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only the buyer can rate this order")
    if order.status not in ("delivered", "payout_released"):
        raise HTTPException(status_code=422, detail="You can rate once the order is delivered")
    existing = db.execute(sqltext("SELECT id FROM seller_ratings WHERE order_id = :oid"), {"oid": payload.order_id}).first()
    if existing:
        raise HTTPException(status_code=422, detail="Already rated")
    db.execute(sqltext("""
        INSERT INTO seller_ratings (id, order_id, seller_id, buyer_key, stars, body, created_at)
        VALUES (:id, :oid, :sid, :bk, :stars, :body, NOW())
    """), {
        "id": uuidlib.uuid4(), "oid": payload.order_id, "sid": str(order.seller_id),
        "bk": str(current_user.id), "stars": payload.stars, "body": (payload.body or "").strip()[:1000] or None,
    })
    db.commit()
    return {"ok": True}


@router.get("/sellers/{seller_id}/reputation")
async def seller_reputation(seller_id: str, db: Session = Depends(get_db)):
    """Public reputation surface — the profile page's proof block. Aggregate
    only: individual review text stays private in v1 (review brigading and
    retaliation dynamics need moderation tooling before public text)."""
    metrics = compute_seller_metrics(db, seller_id)
    return {
        "sellerId": seller_id,
        "ratingAvg": metrics["ratingAvg"],
        "ratingCount": metrics["ratingCount"],
        "orders": metrics["orders"],
        "shipOnTimeRate": metrics["shipOnTimeRate"],
    }


# ─── admin enforcement ─────────────────────────────────────────────────────

class StandingOverrideIn(BaseModel):
    seller_id: str
    action: str = Field(..., pattern="^(suspend|terminate|reinstate)$")
    reason: str = Field(..., min_length=4, max_length=500)


@router.post("/admin/standing-override")
async def standing_override(
    payload: StandingOverrideIn,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Policy violations skip the metrics ladder — admin action terminates or
    suspends directly, always with a human-readable reason (fix-before-strike
    means even termination states what was violated, never a silent kill)."""
    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == payload.seller_id).first()
    if partner is None:
        raise HTTPException(status_code=404, detail="No partner record for that user")
    if payload.action == "terminate":
        partner.status = "terminated"
        partner.suspended_at = datetime.utcnow()
    elif payload.action == "suspend":
        partner.status = "suspended"
        partner.suspended_at = datetime.utcnow()
    else:
        partner.status = "approved"
        partner.suspended_at = None
    partner.status_note = payload.reason
    if payload.action in ("terminate", "suspend"):
        from app.db.models import MarketplaceItem
        db.query(MarketplaceItem).filter(
            MarketplaceItem.seller_id == payload.seller_id,
            MarketplaceItem.status == "live",
        ).update({"status": "delisted"}, synchronize_session=False)
    db.commit()
    return {"ok": True, "status": partner.status}


@router.get("/sellers/{seller_id}/profile")
async def seller_profile(seller_id: str, db: Session = Depends(get_db)):
    """The public hunter profile — IG/TikTok grammar applied to commerce:
    identity, reputation proof, and their live finds. Sellers never build a
    storefront, but the person behind the finds is the trust surface — you
    follow hunters, not stores."""
    user = db.query(User).filter(User.id == seller_id).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="Hunter not found")
    metrics = compute_seller_metrics(db, seller_id)
    from app.db.models import MarketplaceItem
    items = db.query(MarketplaceItem).filter(
        MarketplaceItem.seller_id == seller_id,
        MarketplaceItem.status == "live",
    ).order_by(MarketplaceItem.created_at.desc()).limit(40).all()
    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == seller_id).first()
    name = ((user.display_name or "hunter").strip() or "hunter")[:120]
    return {
        "sellerId": seller_id,
        "name": name,
        "memberSince": user.created_at.isoformat() if getattr(user, "created_at", None) else None,
        "reputation": {
            "ratingAvg": metrics["ratingAvg"],
            "ratingCount": metrics["ratingCount"],
            "orders": metrics["orders"],
            "shipOnTimeRate": metrics["shipOnTimeRate"],
        },
        "tier": partner.tier if partner else None,
        "finds": [{
            "id": str(it.id),
            "title": it.title,
            "price": float(it.price) if it.price is not None else None,
            "photos": it.photos or [],
            "condition": it.condition,
            "quantity": it.quantity,
        } for it in items],
    }
