"""Feed-first marketplace — the owner-directed vision of 2026-12-30.

Partners hold inventory and ship; we are the sales channel + merchant-facing
layer. Products are the atomic unit, distributed algorithmically through the
feed — sellers never build a store. Pricing is comps-validated and the oracle
is PUBLIC on every listing: radical transparency as the trust weapon.

v1 scope per vision §8: item ingestion (4-photo standard), comps-validated
pricing, feed browse, fix-before-strike lifecycle. Orders/commission/boost
machinery land on top of this spine.
"""
import logging
import os
import re
import uuid as uuidlib
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.session import get_db
from app.db.models import User, MarketplaceItem, MarketplacePartner
from app.routers.crm import require_admin
from app.routers.auth import get_current_user, request_ip
from app.core.rate_limit import rate_limit_or_429

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/marketplace", tags=["marketplace"])

VALID_CONDITIONS = {"new", "like_new", "good", "fair", "for_parts"}
VALID_TYPES = {"one_of_one", "commodity"}
LIVE_STATUSES = {"live"}

# photo storage — oracle-box filesystem, served through this router. Same
# operational shape as the media proxy cache; no new infra for v1.
UPLOAD_DIR = os.environ.get("MARKETPLACE_UPLOAD_DIR", os.path.expanduser("~/apps/Bargain/marketplace-photos"))
MAX_PHOTOS = 4  # the 4-photo standard — vision §3
MAX_PHOTO_BYTES = 8 * 1024 * 1024


def _item_payload(item: MarketplaceItem, viewer_is_seller: bool = False) -> dict:
    out = {
        "id": str(item.id),
        "inventoryType": item.inventory_type,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "condition": item.condition,
        "photos": item.photos or [],
        "quantity": item.quantity,
        "price": float(item.price) if item.price is not None else None,
        # the comps oracle is PUBLIC — radical transparency, vision §6
        "comps": {
            "median": float(item.comps_median) if item.comps_median is not None else None,
            "p25": float(item.comps_p25) if item.comps_p25 is not None else None,
            "p75": float(item.comps_p75) if item.comps_p75 is not None else None,
            "count": item.comps_count,
            "checkedAt": item.comps_checked_at.isoformat() if item.comps_checked_at else None,
        },
        "status": item.status,
        "soldAt": item.sold_at.isoformat() if item.sold_at else None,
        "createdAt": item.created_at.isoformat() if item.created_at else None,
        "boosted": bool(item.boosted_until and item.boosted_until > datetime.utcnow()),
        # the transparency weapon, client-renderable: "23% below market"
        "priceVsMedianPct": round((float(item.price) / float(item.comps_median) - 1.0) * 100.0, 1) if (item.comps_median and item.price) else None,
    }
    if viewer_is_seller:
        out["statusNote"] = item.status_note
        out["commissionRate"] = float(item.commission_rate) if item.commission_rate is not None else None
    return out


# ─── partner vetting + throttle (vision §7) ────────────────────────────────

PROBATION_LIVE_CAP = 5       # new partners prove themselves on a small shelf
TRUSTED_LIVE_CAP = 100
GRADUATION_THRESHOLD = 15    # proven orders — vision says 10-20; mid band


def get_or_create_partner(user: User, db: Session) -> MarketplacePartner:
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == user.id).first()
    if row is None:
        row = MarketplacePartner(user_id=user.id)
        db.add(row)
        db.flush()
    return row


def require_approved_partner(user: User, db: Session) -> MarketplacePartner:
    """Listing is partner-gated. The 403 tells the seller exactly how to get
    in — the first cohort is hand-picked, so the answer is 'apply', not a wall."""
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == user.id).first()
    if row is None or row.status == "pending":
        raise HTTPException(status_code=403, detail="Partner approval required — apply via POST /marketplace/partner/apply; the first cohort is hand-picked")
    if row.status == "suspended":
        note = f" — {row.status_note}" if row.status_note else ""
        raise HTTPException(status_code=403, detail=f"Partner account suspended{note}")
    return row


def check_listing_cap(partner: MarketplacePartner, db: Session) -> None:
    """Velocity throttle: probation partners prove themselves on a small shelf.
    Caps are on LIVE listings; graduating is automatic at the proven-order
    threshold — no human bottleneck once the track record exists."""
    cap = TRUSTED_LIVE_CAP if partner.tier == "trusted" else PROBATION_LIVE_CAP
    live = db.query(MarketplaceItem).filter(
        MarketplaceItem.seller_id == partner.user_id,
        MarketplaceItem.status == "live",
    ).count()
    if live >= cap:
        raise HTTPException(status_code=422, detail=f"Live-listing cap reached ({cap} at {partner.tier} tier) — capacity grows automatically with proven orders")


def record_proven_order(user_id, db: Session) -> None:
    """Called by the order pipeline when an order completes delivered +
    undisputed. Auto-graduates at the threshold — the throttle relaxes itself
    on evidence, which is the whole point of measuring."""
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == user_id).first()
    if row is None:
        return
    row.proven_orders = (row.proven_orders or 0) + 1
    if row.tier == "probation" and row.proven_orders >= GRADUATION_THRESHOLD:
        row.tier = "trusted"
        row.status_note = None


def record_dispute(user_id, db: Session) -> None:
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == user_id).first()
    if row is not None:
        row.dispute_count = (row.dispute_count or 0) + 1


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=4, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    condition: str = Field(..., max_length=40)
    price: float = Field(..., gt=0, le=1_000_000)
    inventory_type: str = "one_of_one"
    quantity: int = Field(1, ge=1, le=10_000)

    @field_validator("condition")
    @classmethod
    def _condition_ok(cls, v: str) -> str:
        if v not in VALID_CONDITIONS:
            raise ValueError(f"condition must be one of {sorted(VALID_CONDITIONS)}")
        return v

    @field_validator("inventory_type")
    @classmethod
    def _type_ok(cls, v: str) -> str:
        if v not in VALID_TYPES:
            raise ValueError(f"inventory_type must be one of {sorted(VALID_TYPES)}")
        return v


class ItemUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=4, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    condition: Optional[str] = Field(None, max_length=40)
    price: Optional[float] = Field(None, gt=0, le=1_000_000)
    quantity: Optional[int] = Field(None, ge=0, le=10_000)


def _get_own_item(item_id: str, user: User, db: Session) -> MarketplaceItem:
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    if item.seller_id != user.id:
        raise HTTPException(status_code=403, detail="Not your item")
    return item


# ─── seller side: ingestion ────────────────────────────────────────────────

@router.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(
    body: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a marketplace item in draft. Photos attach separately (the
    4-photo flow), then the seller publishes — listing without at least one
    real photo is rejected for one-of-one finds (no stock-photo-only rule)."""
    rate_limit_or_429("marketplace-create", f"u:{current_user.id}")
    partner = require_approved_partner(current_user, db)
    check_listing_cap(partner, db)
    item = MarketplaceItem(
        seller_id=current_user.id,
        inventory_type=body.inventory_type,
        title=body.title.strip(),
        description=(body.description or "").strip() or None,
        category=body.category,
        condition=body.condition,
        price=body.price,
        quantity=body.quantity if body.inventory_type == "commodity" else 1,
        status="draft",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"ok": True, "item": _item_payload(item, viewer_is_seller=True)}


@router.post("/items/{item_id}/photos", status_code=status.HTTP_201_CREATED)
async def upload_photo(
    item_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Attach one photo (call up to 4x — the 4-photo standard). Photos are
    the anti-mismatch evidence chain: they anchor both buyer trust and any
    later dispute resolution."""
    rate_limit_or_429("marketplace-photo", f"u:{current_user.id}")
    item = _get_own_item(item_id, current_user, db)
    photos = list(item.photos or [])
    if len(photos) >= MAX_PHOTOS:
        raise HTTPException(status_code=422, detail=f"Maximum {MAX_PHOTOS} photos per item")
    ctype = (file.content_type or "").lower()
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(ctype)
    if ext is None:
        raise HTTPException(status_code=422, detail="Photos must be JPEG, PNG or WebP")
    data = await file.read()
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=422, detail="Photo too large (8MB max)")
    if len(data) < 1024:
        raise HTTPException(status_code=422, detail="Photo too small — likely not a real image")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    fname = f"{item.id}-{uuidlib.uuid4().hex[:10]}{ext}"
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as fh:
        fh.write(data)
    photos.append(f"/api/v1/marketplace/photos/{fname}")
    item.photos = photos
    db.commit()
    return {"ok": True, "photos": photos, "count": len(photos)}


@router.get("/photos/{fname}")
async def serve_photo(fname: str):
    """Photos are public — they appear on public listings."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", fname) or ".." in fname:
        raise HTTPException(status_code=400, detail="Bad filename")
    path = os.path.join(UPLOAD_DIR, fname)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Not found")
    media = "image/jpeg" if fname.endswith(".jpg") else "image/png" if fname.endswith(".png") else "image/webp"
    return FileResponse(path, media_type=media, headers={"Cache-Control": "public, max-age=86400, immutable"})


@router.post("/items/{item_id}/price-check")
async def price_check(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The comps oracle at listing time — median sold price for this kind of
    item, cached onto the listing and SHOWN PUBLICLY. Sellers price with data,
    not panic (vision §4 row 5). Quota-frugal: one fresh pull per item per day."""
    item = _get_own_item(item_id, current_user, db)
    if item.comps_checked_at and (datetime.utcnow() - item.comps_checked_at).total_seconds() < 86400:
        return {"ok": True, "cached": True, "item": _item_payload(item, viewer_is_seller=True)}

    query = item.title.strip()[:200]
    # shared comps brain: cache-first through the same snapshot pool the Lens
    # uses — one upstream lookup serves both machines, and a query the Lens
    # already answered costs the marketplace zero quota.
    from app.services.comp_service import query_hash
    from app.db.models import CompSnapshot
    now = datetime.utcnow()
    cond = item.condition or "unknown"
    qhash = query_hash(query) if cond in (None, "", "unknown", "mixed") else query_hash(f"{query} ::condition:{cond}")
    snapshot = db.query(CompSnapshot).filter(CompSnapshot.query_hash == qhash).first()
    fresh = snapshot is not None and snapshot.expires_at and snapshot.expires_at > now
    if not fresh:
        from app.routers.extension import _fetch_and_store_snapshot
        try:
            snapshot = await _fetch_and_store_snapshot(db, query, condition=cond, consumer="marketplace")
        except Exception as e:
            logger.warning("marketplace price-check fetch failed: %s", e)
            raise HTTPException(status_code=502, detail="Comps provider unavailable — try again shortly")
    stats = dict(snapshot.stats or {})
    if stats.get("median") is None:
        raise HTTPException(status_code=422, detail="No sold comps found — pricing data unavailable for this item")

    item.comps_query = query
    item.comps_median = stats.get("median")
    item.comps_p25 = stats.get("p25")
    item.comps_p75 = stats.get("p75")
    item.comps_count = stats.get("sold_count")
    item.comps_checked_at = datetime.utcnow()
    db.commit()
    return {"ok": True, "cached": bool(fresh), "item": _item_payload(item, viewer_is_seller=True)}


@router.post("/items/{item_id}/publish")
async def publish_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Draft → live. Gates: one-of-one finds need at least one real photo
    (the no stock-photo-only rule); every item needs the comps oracle run
    at least once — pricing without data is how race-to-bottom starts."""
    item = _get_own_item(item_id, current_user, db)
    if item.status not in ("draft", "delisted"):
        raise HTTPException(status_code=422, detail=f"Item is {item.status}, not draft")
    if item.inventory_type == "one_of_one" and not (item.photos or []):
        raise HTTPException(status_code=422, detail="One-of-one finds need at least one real photo — no stock-photo-only listings")
    if item.comps_checked_at is None:
        raise HTTPException(status_code=422, detail="Run the price check first — listings are comps-validated, always")
    item.status = "live"
    db.commit()
    return {"ok": True, "item": _item_payload(item, viewer_is_seller=True)}


@router.post("/items/{item_id}/delist")
async def delist_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_own_item(item_id, current_user, db)
    item.status = "delisted"
    db.commit()
    return {"ok": True}


@router.patch("/items/{item_id}")
async def update_item(
    item_id: str,
    body: ItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_own_item(item_id, current_user, db)
    if item.status == "sold":
        raise HTTPException(status_code=422, detail="Sold items are immutable")
    data = body.model_dump(exclude_unset=True)
    if "condition" in data and data["condition"] not in VALID_CONDITIONS:
        raise HTTPException(status_code=422, detail="Invalid condition")
    for k, v in data.items():
        setattr(item, k, v)
    if item.inventory_type == "one_of_one":
        # cap at 1 — but never RESTORE stock here: a quantity of 0 may be a
        # live checkout reservation, and resetting it would double-sell the find
        item.quantity = min(item.quantity, 1)
    db.commit()
    return {"ok": True, "item": _item_payload(item, viewer_is_seller=True)}


@router.get("/mine")
async def my_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(MarketplaceItem)
        .filter(MarketplaceItem.seller_id == current_user.id)
        .order_by(MarketplaceItem.created_at.desc())
        .limit(200)
        .all()
    )
    return {"items": [_item_payload(r, viewer_is_seller=True) for r in rows]}


@router.post("/items/{item_id}/si-draft")
async def si_draft(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The 60-second listing promise (vision §3): seller snaps photos and
    types a few rough words as the title — SI writes the real listing copy.
    Applied directly onto the draft; the seller reviews before publish, so
    nothing reaches buyers unreviewed.

    Copy rules baked into the prompt: no invented brand associations (the IP
    gate is existential), no superlative hype, condition stated honestly —
    the 4 real photos and the description must tell the same story, because
    item-not-as-described is the marketplace killer."""
    rate_limit_or_429("marketplace-si-draft", f"u:{current_user.id}")
    item = _get_own_item(item_id, current_user, db)
    if item.status == "sold":
        raise HTTPException(status_code=422, detail="Sold items are immutable")

    from app.services import llm_client
    if not llm_client.is_configured():
        raise HTTPException(status_code=503, detail="SI drafting is not configured on this deployment")

    cond_label = (item.condition or "").replace("_", " ")
    prompt = (
        "You are the listing writer for a feed-first marketplace. Write listing copy for this item.\n\n"
        f"Seller's rough description: {item.title}\n"
        f"Condition: {cond_label}\n"
        f"Inventory: {'one-of-one secondhand find' if item.inventory_type == 'one_of_one' else 'new commodity item'}\n"
        f"Category hint: {item.category or 'unknown'}\n\n"
        "Rules — every one is a hard constraint:\n"
        "1. NEVER invent a brand, model number, or compatibility the seller did not state. "
        "If the rough input names no brand, the copy is brandless. Counterfeit implication kills the platform.\n"
        "2. No superlatives or hype (no 'amazing', 'best', 'perfect', 'must-have'). State facts plainly.\n"
        "3. Condition must be stated honestly and early — secondhand items say so in the first sentence.\n"
        "4. Title: max 90 chars, most-searchable words first, no emoji, no ALL-CAPS words.\n"
        "5. Description: 2-4 short paragraphs — what it is, condition specifics, what the buyer gets. "
        "No invented specs, dimensions, or materials. Where the seller's input is silent, say less.\n"
        "6. Suggest one category from: electronics, home, kitchen, beauty, toys, pets, clothing, tools, outdoor, collectibles, other.\n\n"
        'Return JSON: {"title": "...", "description": "...", "category": "..."}'
    )
    result = await llm_client.chat_json(
        [{"role": "user", "content": prompt}],
        max_tokens=900,
        temperature=0.4,
    )
    if not result or not result.get("title"):
        raise HTTPException(status_code=502, detail="SI drafting failed — try again, or write the listing manually")

    item.title = str(result["title"]).strip()[:500]
    item.description = str(result.get("description") or "").strip()[:5000] or item.description
    cat = str(result.get("category") or "").strip().lower()
    if cat in {"electronics", "home", "kitchen", "beauty", "toys", "pets", "clothing", "tools", "outdoor", "collectibles", "other"}:
        item.category = cat
    db.commit()
    return {"ok": True, "item": _item_payload(item, viewer_is_seller=True)}


# ─── partner application + admin vetting ───────────────────────────────────

@router.post("/partner/apply", status_code=status.HTTP_201_CREATED)
async def partner_apply(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Apply to sell. The first cohort is hand-picked from the existing
    reseller community (vision §7) — applying is a signal, approval is human."""
    rate_limit_or_429("marketplace-partner-apply", f"u:{current_user.id}")
    row = get_or_create_partner(current_user, db)
    db.commit()
    return {"ok": True, "status": row.status, "tier": row.tier, "appliedAt": row.applied_at.isoformat() if row.applied_at else None}


@router.get("/partner/status")
async def partner_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == current_user.id).first()
    if row is None:
        return {"status": "not_applied"}
    live = db.query(MarketplaceItem).filter(
        MarketplaceItem.seller_id == current_user.id,
        MarketplaceItem.status == "live",
    ).count()
    cap = TRUSTED_LIVE_CAP if row.tier == "trusted" else PROBATION_LIVE_CAP
    return {
        "status": row.status,
        "tier": row.tier,
        "provenOrders": row.proven_orders,
        "graduationAt": GRADUATION_THRESHOLD,
        "liveListings": live,
        "liveCap": cap,
        "statusNote": row.status_note,
        "correctionDeadline": row.correction_deadline.isoformat() if row.correction_deadline else None,
        "pickupAddress": {
            "street": row.pickup_street,
            "city": row.pickup_city,
            "state": row.pickup_state,
            "zip": row.pickup_zip,
            "instructions": row.pickup_instructions,
        } if row.pickup_street else None,
    }


@router.put("/partner/pickup-address")
async def set_pickup_address(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Courier pickup address — Prime same-day integration. Optional; sellers
    without one simply never activate the courier tier (silent standard-carrier
    fallback). Clearing it (all-empty payload) opts back out."""
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == current_user.id).first()
    if row is None:
        raise HTTPException(status_code=403, detail="Apply to sell first — POST /marketplace/partner/apply")

    street = (payload.get("street") or "").strip()[:200]
    city = (payload.get("city") or "").strip()[:100]
    state_ = (payload.get("state") or "").strip()[:50]
    zip_ = (payload.get("zip") or "").strip()[:20]
    instructions = (payload.get("instructions") or "").strip()[:300]

    if not any([street, city, state_, zip_]):
        # opt-out — clear it
        row.pickup_street = row.pickup_city = row.pickup_state = row.pickup_zip = row.pickup_instructions = None
        db.commit()
        return {"ok": True, "pickupAddress": None}

    missing = [n for n, v in [("street", street), ("city", city), ("state", state_), ("zip", zip_)] if not v]
    if missing:
        raise HTTPException(status_code=422, detail=f"incomplete address — missing: {', '.join(missing)}")
    if not zip_[:5].isdigit():
        raise HTTPException(status_code=422, detail="zip must be numeric")

    row.pickup_street = street
    row.pickup_city = city
    row.pickup_state = state_
    row.pickup_zip = zip_
    row.pickup_instructions = instructions or None
    db.commit()
    return {"ok": True, "pickupAddress": {"street": street, "city": city, "state": state_, "zip": zip_, "instructions": instructions or None}}


@router.get("/partner/admin/pending")
async def admin_pending_partners(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(MarketplacePartner).filter(MarketplacePartner.status == "pending").order_by(MarketplacePartner.applied_at).limit(200).all()
    return {"pending": [
        {"userId": str(r.user_id), "appliedAt": r.applied_at.isoformat() if r.applied_at else None,
         "email": r.user.email if r.user else None}
        for r in rows
    ]}


class PartnerDecision(BaseModel):
    note: Optional[str] = Field(None, max_length=500)


@router.post("/partner/admin/{user_id}/approve")
async def admin_approve_partner(
    user_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == UUID(user_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No application from this user")
    row.status = "approved"
    row.approved_at = datetime.utcnow()
    row.approved_by = admin.id
    row.status_note = None
    db.commit()
    return {"ok": True, "status": row.status, "tier": row.tier}


@router.post("/partner/admin/{user_id}/suspend")
async def admin_suspend_partner(
    user_id: str,
    body: PartnerDecision,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Fix-before-strike: suspension MUST carry the reason and what corrects
    it — due process is the differentiation (vision §4 row 6), not a courtesy."""
    if not body.note:
        raise HTTPException(status_code=422, detail="Suspension requires a note — what happened and what corrects it")
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == UUID(user_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Not a partner")
    row.status = "suspended"
    row.suspended_at = datetime.utcnow()
    row.status_note = body.note
    db.commit()
    return {"ok": True, "status": row.status}


@router.post("/partner/admin/{user_id}/reinstate")
async def admin_reinstate_partner(
    user_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == UUID(user_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Not a partner")
    row.status = "approved"
    row.suspended_at = None
    row.correction_deadline = None
    db.commit()
    return {"ok": True, "status": row.status, "tier": row.tier}


def _feed_score(item: MarketplaceItem, now: datetime) -> float:
    """Algorithmic distribution — the vision's core inversion. Nobody else can
    rank by DEAL QUALITY because nobody else prices against the comps oracle:
    an item at 70% of its real market median is objectively a better deal, and
    the feed should say so. Signals in descending weight:

    1. boost — flat-fee promotion, Sponsored-labeled downstream. Paid placement
       outranks everything but is bounded (one flat weight, not an auction)
    2. deal quality — price vs comps median, only when the oracle has spoken.
       Items priced above market get ZERO here — the feed does not help
       overpricing find victims; that's the anti-race-to-bottom mechanism
    3. photo completeness — the 4-photo standard is the trust signal
    4. scarcity — one-of-one is a conversion weapon, worth a nudge
    5. freshness — decays over ~7 days so the feed never feels stale, but
       freshness never outranks an objectively better deal
    """
    score = 0.0
    if item.boosted_until and item.boosted_until > now:
        score += 100.0
    if item.comps_median and item.price:
        ratio = float(item.price) / float(item.comps_median)
        if ratio < 1.0:
            # 0.6 ratio (40% under median) ≈ max deal-quality points; flooring
            # keeps absurd pricing from gaming it — a $1 item priced against a
            # $50 median is more likely miscategorized than generous
            score += max(0.0, min(40.0, (1.0 - ratio) * 100.0))
    photo_count = min(len(item.photos or []), 4)
    score += photo_count * 3.0
    if item.inventory_type == "one_of_one":
        score += 5.0
    if item.created_at:
        age_hours = max(0.0, (now - item.created_at).total_seconds() / 3600.0)
        score += max(0.0, 10.0 * (1.0 - age_hours / 168.0))
    return score


# ─── public side: the feed ─────────────────────────────────────────────────

@router.get("/items")
async def browse_items(
    db: Session = Depends(get_db),
    category: Optional[str] = None,
    limit: int = 40,
    offset: int = 0,
):
    """The feed — products as the atomic unit. Boosted items surface first
    (flat-fee promotion, Sponsored-labeled in the UI layer), then freshest.
    One-of-one scarcity is part of the payload: quantity 1 IS the conversion
    weapon and the client should render it."""
    q = db.query(MarketplaceItem).filter(MarketplaceItem.status.in_(LIVE_STATUSES))
    if category:
        q = q.filter(MarketplaceItem.category == category)
    # ranked in-process: feed volume will be small for a long time, and scoring
    # in Python keeps the signals legible. Revisit to SQL/materialized only when
    # row counts force it — premature machinery is the portfolio disease.
    rows = q.limit(500).all()
    now = datetime.utcnow()
    rows.sort(key=lambda r: _feed_score(r, now), reverse=True)
    window = rows[max(0, offset): max(0, offset) + min(limit, 100)]
    return {"items": [_item_payload(r) for r in window]}


@router.get("/items/{item_id}")
async def item_detail(item_id: str, db: Session = Depends(get_db)):
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None or item.status not in LIVE_STATUSES | {"sold"}:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"item": _item_payload(item)}
