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
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, text as sqltext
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


def _auction_payload_bits(item) -> dict:
    """Auction fields for the public item payload — top bid resolved via the
    item's own session when present (same doctrine as seller_name above)."""
    if (item.sale_format or "buy_now") != "auction":
        return None
    top_amount, bid_count = None, 0
    try:
        from sqlalchemy.orm import object_session
        sess = object_session(item)
        if sess is not None:
            from app.db.models import MarketplaceBid
            top = (sess.query(MarketplaceBid)
                   .filter(MarketplaceBid.item_id == item.id)
                   .order_by(MarketplaceBid.amount.desc(), MarketplaceBid.created_at.asc())
                   .first())
            bid_count = sess.query(MarketplaceBid).filter(MarketplaceBid.item_id == item.id).count()
            top_amount = float(top.amount) if top else None
    except Exception:
        pass
    now = datetime.utcnow()
    return {
        "startBid": float(item.auction_start_bid) if item.auction_start_bid else None,
        "currentBid": top_amount,
        "bidCount": bid_count,
        "endAt": item.auction_end_at.isoformat() + "Z" if item.auction_end_at else None,
        "ended": bool(item.auction_end_at and item.auction_end_at <= now),
        "durationHours": item.auction_duration_hours,
    }


def _item_payload(item: MarketplaceItem, viewer_is_seller: bool = False) -> dict:
    seller_name = None
    try:
        # no relationship on the model — the object session resolves the seller
        # row directly. feed volumes are small; revisit to a join if profiling
        # ever says otherwise.
        from sqlalchemy.orm import object_session
        sess = object_session(item)
        if sess is not None and item.seller_id:
            seller = sess.get(User, item.seller_id)
            if seller is not None:
                seller_name = ((seller.display_name or "hunter").strip() or "hunter")[:120]
    except Exception:
        seller_name = None
    out = {
        "id": str(item.id),
        "sellerId": str(item.seller_id) if item.seller_id else None,
        "sellerName": seller_name,
        "inventoryType": item.inventory_type,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "condition": item.condition,
        "photos": item.photos or [],
        "videoUrl": item.video_url,
        "voiceoverUrl": item.voiceover_url,
        "variants": item.variants or [],
        "quantity": item.quantity,
        "price": float(item.price) if item.price is not None else None,
        # the comps oracle is PUBLIC — radical transparency, vision §6
        "comps": {
            "median": float(item.comps_median) if item.comps_median is not None else None,
            "p25": float(item.comps_p25) if item.comps_p25 is not None else None,
            "p75": float(item.comps_p75) if item.comps_p75 is not None else None,
            "count": item.comps_count,
            "checkedAt": item.comps_checked_at.isoformat() + "Z" if item.comps_checked_at else None,
        },
        # auction state — the anti-TikTok format: persistent auctions where
        # the comps above sit right next to the bid. transparency, always.
        "saleFormat": item.sale_format or "buy_now",
        "auction": _auction_payload_bits(item),
        "dropAt": item.drop_at.isoformat() + "Z" if item.drop_at else None,
        "status": item.status,
        "soldAt": item.sold_at.isoformat() + "Z" if item.sold_at else None,
        "createdAt": item.created_at.isoformat() + "Z" if item.created_at else None,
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


def _validate_variants(raw, inventory_type: str) -> list:
    """Variants belong to commodity items only — a one-of-one find IS the
    variant. Each entry: label required, price positive, quantity sane."""
    if not raw:
        return []
    if inventory_type != "commodity":
        raise HTTPException(status_code=422, detail="Variants only apply to commodity items — a one-of-one find is one-of-one")
    if not isinstance(raw, list) or len(raw) > 60:
        raise HTTPException(status_code=422, detail="Variants must be a list of at most 60 entries")
    out = []
    for v in raw:
        if not isinstance(v, dict) or not str(v.get("label") or "").strip():
            raise HTTPException(status_code=422, detail="Every variant needs a label")
        try:
            price = float(v.get("price")) if v.get("price") is not None else None
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="Variant price must be a number")
        if price is not None and not (0 < price <= 1_000_000):
            raise HTTPException(status_code=422, detail="Variant price out of range")
        try:
            qty = int(v.get("quantity", 0))
        except (TypeError, ValueError):
            qty = 0
        out.append({
            "label": str(v["label"]).strip()[:120],
            "attrs": {str(k)[:40]: str(val)[:80] for k, val in (v.get("attrs") or {}).items()} if isinstance(v.get("attrs"), dict) else {},
            "price": price,
            "quantity": max(0, min(qty, 100_000)),
            "sku": str(v.get("sku") or "")[:60] or None,
        })
    return out


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=4, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    category: Optional[str] = Field(None, max_length=100)
    condition: str = Field(..., max_length=40)
    price: float = Field(..., gt=0, le=1_000_000)
    inventory_type: str = "one_of_one"
    quantity: int = Field(1, ge=1, le=10_000)
    variants: Optional[list] = None
    sale_format: str = "buy_now"  # buy_now | auction
    auction_start_bid: Optional[float] = Field(None, gt=0, le=1_000_000)
    auction_duration_hours: Optional[int] = Field(None, ge=1, le=24 * 14)
    drop_at: Optional[datetime] = None
    # supplier linkage — house-sourced commodity inventory (selection pipeline).
    supplier: Optional[str] = Field(None, max_length=40)
    supplier_pid: Optional[str] = Field(None, max_length=80)
    supplier_vid: Optional[str] = Field(None, max_length=80)
    supplier_cost: Optional[float] = Field(None, ge=0)
    supplier_freight: Optional[float] = Field(None, ge=0)
    fulfills_demands: Optional[list] = None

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
    variants: Optional[list] = None
    sale_format: Optional[str] = None
    auction_start_bid: Optional[float] = Field(None, gt=0, le=1_000_000)
    auction_duration_hours: Optional[int] = Field(None, ge=1, le=24 * 14)
    drop_at: Optional[datetime] = None


def _get_own_item(item_id: str, user: User, db: Session) -> MarketplaceItem:
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    if item.seller_id != user.id:
        raise HTTPException(status_code=403, detail="Not your item")
    return item


# ─── seller side: ingestion ────────────────────────────────────────────────

@router.post("/items", status_code=status.HTTP_201_CREATED)
def create_item(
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
    if body.drop_at is not None:
        now_utc = datetime.utcnow()
        naive = body.drop_at.replace(tzinfo=None) if body.drop_at.tzinfo else body.drop_at
        if naive < now_utc - timedelta(minutes=5):
            raise HTTPException(status_code=422, detail="drop time is in the past")
        if naive > now_utc + timedelta(days=14):
            raise HTTPException(status_code=422, detail="drops can schedule at most 14 days out")
        body.drop_at = naive
    if body.sale_format not in ("buy_now", "auction"):
        raise HTTPException(status_code=422, detail="sale_format must be buy_now or auction")
    if body.sale_format == "auction":
        if not body.auction_start_bid:
            raise HTTPException(status_code=422, detail="auctions need a starting bid")
        if not body.auction_duration_hours:
            raise HTTPException(status_code=422, detail="auctions need a duration in hours")
    item = MarketplaceItem(
        seller_id=current_user.id,
        inventory_type=body.inventory_type,
        title=body.title.strip(),
        description=(body.description or "").strip() or None,
        category=body.category,
        condition=body.condition,
        price=body.price if body.sale_format == "buy_now" else (body.auction_start_bid or body.price),
        quantity=body.quantity if body.inventory_type == "commodity" else 1,
        variants=_validate_variants(body.variants, body.inventory_type),
        sale_format=body.sale_format,
        auction_start_bid=body.auction_start_bid if body.sale_format == "auction" else None,
        auction_duration_hours=body.auction_duration_hours if body.sale_format == "auction" else None,
        drop_at=body.drop_at,
        supplier=(body.supplier or "").strip() or None,
        supplier_pid=(body.supplier_pid or "").strip() or None,
        supplier_vid=(body.supplier_vid or "").strip() or None,
        supplier_cost=body.supplier_cost,
        supplier_freight=body.supplier_freight,
        fulfills_demands=body.fulfills_demands or [],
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


MAX_VIDEO_BYTES = 60 * 1024 * 1024  # 60MB — a minute or two of phone video
MAX_AUDIO_BYTES = 10 * 1024 * 1024


@router.post("/items/{item_id}/video", status_code=status.HTTP_201_CREATED)
async def upload_video(
    item_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Motion is the feed's native language — a listing with video IS the
    TikTok-shape card. One video per item; re-upload replaces. Browser truth:
    autoplay with sound is locked until first tap, so clients render muted
    with a tap-for-sound affordance — that is the TikTok pattern itself."""
    rate_limit_or_429("marketplace-video", f"u:{current_user.id}")
    item = _get_own_item(item_id, current_user, db)
    ctype = (file.content_type or "").lower()
    ext = {"video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm"}.get(ctype)
    if ext is None:
        raise HTTPException(status_code=422, detail="Video must be MP4, MOV or WebM")
    data = await file.read()
    if len(data) > MAX_VIDEO_BYTES:
        raise HTTPException(status_code=422, detail="Video too large (60MB max)")
    if len(data) < 2048:
        raise HTTPException(status_code=422, detail="Video too small — likely not a real file")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    # replace — one motion per card
    if item.video_url:
        old = item.video_url.rsplit("/", 1)[-1]
        try:
            os.remove(os.path.join(UPLOAD_DIR, old))
        except OSError:
            pass
    fname = f"vid-{item.id}-{uuidlib.uuid4().hex[:8]}{ext}"
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as fh:
        fh.write(data)
    item.video_url = f"/api/v1/marketplace/photos/{fname}"
    db.commit()
    return {"ok": True, "videoUrl": item.video_url}


@router.post("/items/{item_id}/voiceover", status_code=status.HTTP_201_CREATED)
async def upload_voiceover(
    item_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The seller's own voice over the card — 'this is the exact unit, listen
    to the hinge' is trust no stock copy can fake. Plays under the motion."""
    rate_limit_or_429("marketplace-voiceover", f"u:{current_user.id}")
    item = _get_own_item(item_id, current_user, db)
    ctype = (file.content_type or "").lower()
    ext = {"audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a",
           "audio/webm": ".webm", "audio/wav": ".wav", "audio/x-wav": ".wav",
           "audio/ogg": ".ogg", "audio/aac": ".aac"}.get(ctype)
    if ext is None:
        raise HTTPException(status_code=422, detail="Voiceover must be MP3, M4A, WAV, WebM or OGG audio")
    data = await file.read()
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=422, detail="Voiceover too large (10MB max)")
    if len(data) < 1024:
        raise HTTPException(status_code=422, detail="Audio too small — likely not a real recording")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    if item.voiceover_url:
        old = item.voiceover_url.rsplit("/", 1)[-1]
        try:
            os.remove(os.path.join(UPLOAD_DIR, old))
        except OSError:
            pass
    fname = f"vox-{item.id}-{uuidlib.uuid4().hex[:8]}{ext}"
    with open(os.path.join(UPLOAD_DIR, fname), "wb") as fh:
        fh.write(data)
    item.voiceover_url = f"/api/v1/marketplace/photos/{fname}"
    db.commit()
    return {"ok": True, "voiceoverUrl": item.voiceover_url}


@router.get("/photos/{fname}")
def serve_photo(fname: str):
    """Photos are public — they appear on public listings."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", fname) or ".." in fname:
        raise HTTPException(status_code=400, detail="Bad filename")
    path = os.path.join(UPLOAD_DIR, fname)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Not found")
    MEDIA_TYPES = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
        ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
        ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav", ".ogg": "audio/ogg", ".aac": "audio/aac",
    }
    ext = "." + fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    # audio/webm shares the extension with video/webm — the vox- prefix disambiguates
    if ext == ".webm" and fname.startswith("vox-"):
        media = "audio/webm"
    else:
        media = MEDIA_TYPES.get(ext)
    if media is None:
        raise HTTPException(status_code=404, detail="Not found")
    # video needs range support for scrubbing — FileResponse handles it natively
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
def publish_item(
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
    _ensure_agreement_columns(db)
    partner = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == current_user.id).first()
    accepted = getattr(partner, "agreement_version", None) if partner else None
    if accepted != CURRENT_AGREEMENT_VERSION:
        raise HTTPException(status_code=428, detail="Accept the Partner Seller Agreement first — one click, at /sell/agreement")
    item.status = "live"
    if item.sale_format == "auction" and item.auction_end_at is None:
        from datetime import timedelta as _td
        item.auction_end_at = datetime.utcnow() + _td(hours=int(item.auction_duration_hours or 72))
    db.commit()
    notified = _notify_demand_requesters(db, item)
    return {"ok": True, "demand_notified": notified, "item": _item_payload(item, viewer_is_seller=True)}


def _notify_demand_requesters(db: Session, item) -> int:
    """The demand loop closing: when a listing carrying ``fulfills_demands``
    (normalized request titles from the selection pipeline) goes live, email
    every user who requested one of those titles. Deduped per user+item by
    the ProductRequestNotification insert — re-publish cycles can't spam.
    Never raises: a notification bug must not block a publish."""
    try:
        from app.db.models import ProductRequest, ProductRequestNotification, User as _User
        from app.services.email_service import send_demand_fulfilled_email
        terms = [t for t in (item.fulfills_demands or []) if t]
        if not terms:
            return 0
        rows = (
            db.query(ProductRequest)
            .filter(ProductRequest.normalized_title.in_(terms))
            .all()
        )
        if not rows:
            return 0
        sent = 0
        seen_users = set()
        for r in rows:
            if r.user_id in seen_users:
                continue
            seen_users.add(r.user_id)
            # dedup: insert-if-absent; email only when the row is genuinely new
            existing = (
                db.query(ProductRequestNotification)
                .filter(ProductRequestNotification.user_id == r.user_id,
                        ProductRequestNotification.item_id == item.id)
                .first()
            )
            if existing:
                continue
            db.add(ProductRequestNotification(user_id=r.user_id, item_id=item.id))
            db.flush()
            user = db.query(_User).filter(_User.id == r.user_id).first()
            if user and getattr(user, "email", None):
                try:
                    send_demand_fulfilled_email(
                        user.email, item.title, str(item.id), float(item.price or 0),
                        quantity_wanted=int(getattr(r, "quantity_wanted", 1) or 1),
                        first_name=getattr(user, "first_name", None),
                    )
                    sent += 1
                except Exception:
                    pass  # one bad send must not block the rest
        db.commit()
        return sent
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return 0


@router.post("/items/{item_id}/delist")
def delist_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_own_item(item_id, current_user, db)
    item.status = "delisted"
    db.commit()
    return {"ok": True}


@router.patch("/items/{item_id}")
def update_item(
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
    if "variants" in data:
        data["variants"] = _validate_variants(data["variants"], item.inventory_type)
    if "sale_format" in data:
        if data["sale_format"] not in ("buy_now", "auction"):
            raise HTTPException(status_code=422, detail="sale_format must be buy_now or auction")
        # format is locked once the market has spoken — a live bid is a
        # promise to a buyer, and promises don't get repriced mid-flight.
        from app.db.models import MarketplaceBid
        has_bids = db.query(MarketplaceBid).filter(MarketplaceBid.item_id == item.id).first() is not None
        if has_bids and data["sale_format"] != item.sale_format:
            raise HTTPException(status_code=409, detail="Can't change the format once bids exist")
    if data.get("sale_format") == "auction" or (item.sale_format == "auction" and ("auction_start_bid" in data or "auction_duration_hours" in data)):
        from app.db.models import MarketplaceBid
        has_bids = db.query(MarketplaceBid).filter(MarketplaceBid.item_id == item.id).first() is not None
        if has_bids:
            raise HTTPException(status_code=409, detail="Can't retune an auction once bids exist")
    for k, v in data.items():
        setattr(item, k, v)
    if item.inventory_type == "one_of_one":
        # cap at 1 — but never RESTORE stock here: a quantity of 0 may be a
        # live checkout reservation, and resetting it would double-sell the find
        item.quantity = min(item.quantity, 1)
    db.commit()
    return {"ok": True, "item": _item_payload(item, viewer_is_seller=True)}


@router.get("/mine")
def my_items(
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

def _ensure_agreement_columns(db: Session) -> None:
    db.execute(sqltext("ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS agreement_version VARCHAR(20)"))
    db.execute(sqltext("ALTER TABLE marketplace_partners ADD COLUMN IF NOT EXISTS agreement_accepted_at TIMESTAMP"))
    db.commit()


# bump this when the agreement text materially changes — re-acceptance is
# enforced at publish time by version comparison, never silently retroactive
CURRENT_AGREEMENT_VERSION = "v1-2026-12-31"


@router.post("/partner/accept-agreement")
def accept_agreement(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recorded consent to the Partner Seller Agreement — version + timestamp
    on the partner row. Continued listing constitutes acceptance per the
    agreement, but the explicit clickthrough is the clean paper trail."""
    _ensure_agreement_columns(db)
    partner = get_or_create_partner(current_user, db)
    db.execute(sqltext(
        "UPDATE marketplace_partners SET agreement_version = :v, agreement_accepted_at = NOW() WHERE id = :pid"
    ), {"v": CURRENT_AGREEMENT_VERSION, "pid": str(partner.id)})
    db.commit()
    return {"ok": True, "version": CURRENT_AGREEMENT_VERSION}


@router.post("/partner/apply", status_code=status.HTTP_201_CREATED)
def partner_apply(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Apply to sell. The first cohort is hand-picked from the existing
    reseller community (vision §7) — applying is a signal, approval is human."""
    rate_limit_or_429("marketplace-partner-apply", f"u:{current_user.id}")
    row = get_or_create_partner(current_user, db)
    db.commit()
    # the application is a signal — a silent queue is where recruiting funnels
    # go to die. fire-and-forget: the apply itself never fails on email trouble
    if row.status == "pending":
        try:
            from app.services import email_service
            email_service.send_partner_application_ops(current_user.email or "unknown")
        except Exception as exc:
            logger.warning("partner application ops notice failed user=%s: %s", current_user.id, exc)
    return {"ok": True, "status": row.status, "tier": row.tier, "appliedAt": row.applied_at.isoformat() + "Z" if row.applied_at else None}


@router.get("/partner/status")
def partner_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(MarketplacePartner).filter(MarketplacePartner.user_id == current_user.id).first()
    if row is None:
        return {"status": "not_applied"}
    _ensure_agreement_columns(db)
    live = db.query(MarketplaceItem).filter(
        MarketplaceItem.seller_id == current_user.id,
        MarketplaceItem.status == "live",
    ).count()
    cap = TRUSTED_LIVE_CAP if row.tier == "trusted" else PROBATION_LIVE_CAP
    return {
        "status": row.status,
        "tier": row.tier,
        "agreementVersion": (lambda r: r[0] if r else None)(db.execute(
            sqltext("SELECT agreement_version FROM marketplace_partners WHERE id = :pid"),
            {"pid": str(row.id)}).first()),
        "provenOrders": row.proven_orders,
        "graduationAt": GRADUATION_THRESHOLD,
        "liveListings": live,
        "liveCap": cap,
        "statusNote": row.status_note,
        "correctionDeadline": row.correction_deadline.isoformat() + "Z" if row.correction_deadline else None,
        "pickupAddress": {
            "street": row.pickup_street,
            "city": row.pickup_city,
            "state": row.pickup_state,
            "zip": row.pickup_zip,
            "instructions": row.pickup_instructions,
        } if row.pickup_street else None,
    }


@router.put("/partner/pickup-address")
def set_pickup_address(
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
def admin_pending_partners(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(MarketplacePartner).filter(MarketplacePartner.status == "pending").order_by(MarketplacePartner.applied_at).limit(200).all()
    return {"pending": [
        {"userId": str(r.user_id), "appliedAt": r.applied_at.isoformat() + "Z" if r.applied_at else None,
         "email": r.user.email if r.user else None}
        for r in rows
    ]}


@router.get("/partner/admin/directory")
def admin_partner_directory(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """The whole partner roster — oversight surface for the sellers console.
    Standing grades ride along so enforcement decisions have their inputs."""
    rows = db.query(MarketplacePartner).order_by(MarketplacePartner.applied_at.desc()).limit(500).all()
    out = []
    for r in rows:
        live = db.query(MarketplaceItem).filter(
            MarketplaceItem.seller_id == r.user_id, MarketplaceItem.status == "live").count()
        out.append({
            "userId": str(r.user_id),
            "email": r.user.email if r.user else None,
            "status": r.status, "tier": r.tier,
            "provenOrders": r.proven_orders, "disputes": r.dispute_count,
            "liveListings": live,
            "appliedAt": r.applied_at.isoformat() + "Z" if r.applied_at else None,
            "statusNote": r.status_note,
        })
    return {"partners": out}


class PartnerDecision(BaseModel):
    note: Optional[str] = Field(None, max_length=500)


@router.post("/partner/admin/{user_id}/approve")
def admin_approve_partner(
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
    # the recruiting funnel dies silently if approval never reaches the seller —
    # fire-and-forget: email failure must never block or fail the vetting action
    try:
        seller = db.query(User).filter(User.id == row.user_id).first()
        if seller and seller.email:
            from app.services import email_service
            cap = TRUSTED_LIVE_CAP if row.tier == "trusted" else PROBATION_LIVE_CAP
            email_service.send_partner_approved_email(
                seller.email, row.tier, cap, GRADUATION_THRESHOLD,
                first_name=getattr(seller, "first_name", None),
            )
    except Exception as e:
        logger.warning("partner approval email failed for user=%s: %s", user_id, e)
    return {"ok": True, "status": row.status, "tier": row.tier}


@router.post("/partner/admin/{user_id}/suspend")
def admin_suspend_partner(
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
    # due process delivered, not just recorded — the note exists precisely so
    # the seller can read what happened and what corrects it
    try:
        seller = db.query(User).filter(User.id == row.user_id).first()
        if seller and seller.email:
            from app.services import email_service
            email_service.send_partner_suspended_email(
                seller.email, body.note,
                first_name=getattr(seller, "first_name", None),
            )
    except Exception as e:
        logger.warning("partner suspension email failed for user=%s: %s", user_id, e)
    return {"ok": True, "status": row.status}


@router.post("/partner/admin/{user_id}/reinstate")
def admin_reinstate_partner(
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


def _feed_score(item: MarketplaceItem, now: datetime, likes: int = 0) -> float:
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
    6. social proof — likes, log-scaled and capped: the crowd's vote matters
       but never drowns objective deal quality (a viral overpriced item is
       still overpriced). Owner directive 2026-12-31.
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
    if likes > 0:
        import math
        score += min(25.0, 8.0 * math.log1p(likes))
    return score


# ─── public side: the feed ─────────────────────────────────────────────────

@router.get("/search")
def search_marketplace(
    q: str,
    db: Session = Depends(get_db),
    limit: int = 24,
):
    """Unified search across both inventories — hunter listings and the
    affiliate deal engine — because a buyer hunting 'air fryer' doesn't care
    which shelf it lives on. The feed has no search without this, and
    highest-intent buyers are the ones typing."""
    term = (q or "").strip()
    if len(term) < 2:
        raise HTTPException(status_code=422, detail="query too short")
    if len(term) > 120:
        term = term[:120]
    like = f"%{term}%"

    items = (db.query(MarketplaceItem)
             .filter(MarketplaceItem.status.in_(LIVE_STATUSES),
                     (MarketplaceItem.title.ilike(like)) | (MarketplaceItem.description.ilike(like)))
             .order_by(MarketplaceItem.created_at.desc())
             .limit(min(limit, 60)).all())

    deals_out: list[dict] = []
    try:
        from app.db.models import ArbitrageDeal
        from decimal import Decimal
        drows = (db.query(ArbitrageDeal)
                 .filter(ArbitrageDeal.is_profitable == True,
                         ArbitrageDeal.status == "active",
                         ArbitrageDeal.historical_avg != None,
                         ArbitrageDeal.buy_price > 0,
                         ArbitrageDeal.buy_price <= ArbitrageDeal.historical_avg * Decimal("0.8"),
                         ArbitrageDeal.title.ilike(like))
                 .order_by(ArbitrageDeal.detected_at.desc())
                 .limit(min(limit, 60)).all())
        for d in drows:
            deals_out.append({
                "id": str(d.id),
                "asin": d.asin,
                "title": d.title,
                "image_url": d.image_url,
                "buy_url": d.buy_url,
                "buy_price": float(d.buy_price) if d.buy_price is not None else None,
                "sell_price": float(d.sell_price) if d.sell_price is not None else None,
                "historical_avg": float(d.historical_avg) if d.historical_avg is not None else None,
                "deal_tier": d.deal_tier,
                "retailer": d.retailer,
                "category": d.category,
                "niche": d.niche,
                "deal_source": d.deal_source,
                "is_profitable": bool(d.is_profitable),
                "status": d.status,
                "detected_at": d.detected_at.isoformat() + "Z" if d.detected_at else None,
            })
    except Exception as exc:
        logger.warning("deal-side search failed (items still returned): %s", exc)

    return {"query": term, "items": [_item_payload(r) for r in items], "deals": deals_out,
            "counts": {"items": len(items), "deals": len(deals_out)}}


@router.get("/items")
def browse_items(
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
    like_counts: dict[str, int] = {}
    if rows:
        try:
            _ensure_feed_likes_table(db)
            from sqlalchemy import text as _t
            ids = [str(r.id) for r in rows]
            params = {f"id{i}": v for i, v in enumerate(ids)}
            in_clause = ", ".join(f":id{i}" for i in range(len(ids)))
            for row in db.execute(_t(
                f"SELECT target_id, COUNT(*) AS c FROM feed_likes WHERE target_type = 'item' AND target_id IN ({in_clause}) GROUP BY target_id"
            ), params).mappings():
                like_counts[row["target_id"]] = row["c"]
        except Exception as e:
            logger.warning("feed like-count join failed (ranking proceeds without social proof): %s", e)
    rows.sort(key=lambda r: _feed_score(r, now, like_counts.get(str(r.id), 0)), reverse=True)
    window = rows[max(0, offset): max(0, offset) + min(limit, 100)]
    return {"items": [_item_payload(r) for r in window]}


@router.get("/items/{item_id}")
def item_detail(item_id: str, db: Session = Depends(get_db)):
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == UUID(item_id)).first()
    if item is None or item.status not in LIVE_STATUSES | {"sold"}:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"item": _item_payload(item)}


# ─── feed comments — the social proof layer on every card ─────────────────
# Owner directive 2026-12-31: users comment and share on feed cards, the
# TikTok/IG grammar. Comments attach to either feed species (marketplace
# items or arbitrage deals) through one generic table — the feed is one
# surface, so the conversation layer is one table. Lazy DDL same pattern as
# the rest of the fleet (prod runs no migrations at boot).

def _ensure_feed_comments_table(db: Session) -> None:
    from sqlalchemy import text as _t
    db.execute(_t("""
        CREATE TABLE IF NOT EXISTS feed_comments (
            id UUID PRIMARY KEY,
            target_type VARCHAR(10) NOT NULL,
            target_id VARCHAR(64) NOT NULL,
            user_id UUID REFERENCES users(id),
            author_name VARCHAR(120) NOT NULL,
            body TEXT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'published',
            created_at TIMESTAMP NOT NULL DEFAULT NOW()
        )
    """))
    db.execute(_t("CREATE INDEX IF NOT EXISTS ix_feed_comments_target ON feed_comments (target_type, target_id)"))
    db.commit()


class FeedCommentIn(BaseModel):
    target_type: str = Field(..., pattern="^(item|deal)$")
    target_id: str = Field(..., min_length=4, max_length=64)
    body: str = Field(..., min_length=1, max_length=1000)


@router.get("/feed-comments")
def list_feed_comments(target_type: str, target_id: str, db: Session = Depends(get_db)):
    """Public read — comment threads are part of the product surface, like
    TikTok. Newest first, cap 100: feed cards don't need pagination yet."""
    if target_type not in ("item", "deal"):
        raise HTTPException(status_code=422, detail="target_type must be item or deal")
    _ensure_feed_comments_table(db)
    from sqlalchemy import text as _t
    rows = db.execute(_t("""
        SELECT id, author_name, body, created_at, user_id FROM feed_comments
        WHERE target_type = :tt AND target_id = :tid AND status = 'published'
        ORDER BY created_at DESC LIMIT 100
    """), {"tt": target_type, "tid": target_id}).mappings().all()
    count = db.execute(_t("""
        SELECT COUNT(*) AS c FROM feed_comments
        WHERE target_type = :tt AND target_id = :tid AND status = 'published'
    """), {"tt": target_type, "tid": target_id}).scalar() or 0
    return {
        "count": count,
        "comments": [
            {"id": str(r["id"]), "authorName": r["author_name"], "body": r["body"],
             "createdAt": r["created_at"].isoformat() + "Z" if r["created_at"] else None,
             "mine": False, "userId": str(r["user_id"]) if r["user_id"] else None}
            for r in rows
        ],
    }


@router.post("/feed-comments", status_code=status.HTTP_201_CREATED)
def create_feed_comment(
    payload: FeedCommentIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("feed-comment", f"u:{current_user.id}")
    _ensure_feed_comments_table(db)
    cid = uuidlib.uuid4()
    author = (current_user.display_name or "hunter").strip()[:120] or "hunter"
    body = payload.body.strip()
    if not body:
        raise HTTPException(status_code=422, detail="Empty comment")
    from sqlalchemy import text as _t
    db.execute(_t("""
        INSERT INTO feed_comments (id, target_type, target_id, user_id, author_name, body, status, created_at)
        VALUES (:id, :tt, :tid, :uid, :an, :body, 'published', NOW())
    """), {"id": cid, "tt": payload.target_type, "tid": payload.target_id,
           "uid": current_user.id, "an": author, "body": body[:1000]})
    db.commit()
    return {"ok": True, "id": str(cid)}


@router.delete("/feed-comments/{comment_id}")
def delete_feed_comment(
    comment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_feed_comments_table(db)
    from sqlalchemy import text as _t
    row = db.execute(_t("SELECT user_id FROM feed_comments WHERE id = :id"), {"id": comment_id}).mappings().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Comment not found")
    is_admin = getattr(current_user, "role", None) == "admin"
    if str(row["user_id"]) != str(current_user.id) and not is_admin:
        raise HTTPException(status_code=403, detail="Not your comment")
    db.execute(_t("UPDATE feed_comments SET status = 'hidden' WHERE id = :id"), {"id": comment_id})
    db.commit()
    return {"ok": True}


# ─── url import — paste any product link, pull the listing content ─────────
# Owner directive 2026-12-31: listing must be seamless when the product
# already exists somewhere on the internet. We fetch the page server-side,
# parse schema.org JSON-LD first (the cleanest product data on the web),
# fall back to OpenGraph, and prefill the listing draft. The seller reviews
# everything before publish — imported content is a draft, never autopublished.

import ipaddress
import socket
from urllib.parse import urlparse

_BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
MAX_IMPORT_HTML_BYTES = 2 * 1024 * 1024
MAX_IMPORT_IMAGE_BYTES = 8 * 1024 * 1024


def _host_is_public(hostname: str) -> bool:
    """SSRF guard — the fetcher must never reach loopback, private, link-local
    or reserved space. Resolves DNS and checks every answer."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return False
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return False
    return True


def _validated_public_url(url: str) -> str:
    url = (url or "").strip()[:2048]
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=422, detail="Only http/https URLs")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=422, detail="URLs with credentials are not allowed")
    if not parsed.hostname:
        raise HTTPException(status_code=422, detail="Invalid URL")
    if not _host_is_public(parsed.hostname):
        raise HTTPException(status_code=422, detail="That host is not reachable")
    return url


async def _fetch_public(url: str, want_bytes: int, accept: str) -> tuple[bytes, str, str]:
    """Fetch a validated public URL with redirect re-validation (redirects are
    the classic SSRF bypass — every hop is re-checked). Returns (body, final_url, content_type)."""
    import httpx
    current = _validated_public_url(url)
    async with httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(15.0, connect=8.0)) as client:
        for _ in range(5):  # manual redirect walk, each hop re-validated
            resp = await client.get(current, headers={"User-Agent": _BROWSER_UA, "Accept": accept})
            if resp.is_redirect:
                loc = resp.headers.get("location", "")
                if not loc:
                    raise HTTPException(status_code=502, detail="Bad redirect from that site")
                current = _validated_public_url(httpx.URL(current).join(loc).human_repr())
                continue
            if resp.status_code != 200:
                raise HTTPException(status_code=502, detail=f"That site answered {resp.status_code} — some retailers block robots; try another link or enter details manually")
            body = resp.content[:want_bytes]
            return body, str(resp.url), (resp.headers.get("content-type") or "").lower()
    raise HTTPException(status_code=502, detail="Too many redirects")


def _walk_jsonld(node, out: dict) -> None:
    """Depth-first hunt for schema.org/Product in any JSON-LD shape — bare
    object, array, or @graph container."""
    if isinstance(node, list):
        for x in node:
            _walk_jsonld(x, out)
        return
    if not isinstance(node, dict):
        return
    if "@graph" in node:
        _walk_jsonld(node["@graph"], out)
    types = node.get("@type") or []
    if isinstance(types, str):
        types = [types]
    if any(str(t).lower() == "product" for t in types) and not out.get("found"):
        out["found"] = True
        out["name"] = node.get("name")
        out["description"] = node.get("description")
        img = node.get("image")
        if isinstance(img, str):
            out["images"] = [img]
        elif isinstance(img, list):
            out["images"] = [i if isinstance(i, str) else i.get("url") for i in img if i]
        elif isinstance(img, dict):
            out["images"] = [img.get("url")] if img.get("url") else []
        brand = node.get("brand")
        if isinstance(brand, dict):
            out["brand"] = brand.get("name")
        elif isinstance(brand, str):
            out["brand"] = brand
        offers = node.get("offers")
        if isinstance(offers, list):
            offers = offers[0] if offers else None
        if isinstance(offers, dict):
            price = offers.get("price") or offers.get("lowPrice")
            try:
                out["price"] = float(price) if price is not None else None
            except (TypeError, ValueError):
                out["price"] = None
        out["category"] = node.get("category") if isinstance(node.get("category"), str) else None


class ImportUrlIn(BaseModel):
    url: str = Field(..., min_length=8, max_length=2048)


@router.post("/import-url")
async def import_url(
    payload: ImportUrlIn,
    current_user: User = Depends(get_current_user),
):
    """Paste a product link from anywhere on the internet — we pull the title,
    description, price and images so the listing drafts itself. The seller
    reviews everything; nothing here publishes."""
    rate_limit_or_429("marketplace-import", f"u:{current_user.id}")
    body, final_url, ctype = await _fetch_public(payload.url, MAX_IMPORT_HTML_BYTES, "text/html,*/*")
    if "html" not in ctype and not body[:200].lstrip().lower().startswith(b"<!doctype") and b"<html" not in body[:512].lower():
        raise HTTPException(status_code=422, detail="That link doesn't look like a product page")

    from bs4 import BeautifulSoup
    soup = BeautifulSoup(body.decode("utf-8", errors="replace"), "lxml")

    # pass 1: schema.org Product in JSON-LD — the structured-data jackpot
    found: dict = {"images": []}
    import json as _json
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            _walk_jsonld(_json.loads(tag.string or tag.get_text() or ""), found)
        except (ValueError, TypeError):
            continue
        if found.get("found"):
            break

    # pass 2: OpenGraph fallback / gap-fill
    def og(prop: str) -> Optional[str]:
        t = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        return (t.get("content") or "").strip() if t and t.get("content") else None

    title = (found.get("name") or og("og:title") or "").strip()
    if not title and soup.title and soup.title.string:
        title = soup.title.string.strip()
    description = (found.get("description") or og("og:description") or og("description") or "").strip()
    images = list(found.get("images") or [])
    og_img = og("og:image")
    if og_img and og_img not in images:
        images.append(og_img)
    price = found.get("price")
    if price is None:
        raw = og("product:price:amount") or og("og:price:amount")
        try:
            price = float(raw) if raw else None
        except (TypeError, ValueError):
            price = None

    # absolutize image urls against the final page url; https only for photos we proxy
    import httpx as _hx
    base = final_url
    abs_images: list[str] = []
    for u in images:
        if not u:
            continue
        au = _hx.URL(base).join(u).human_repr()
        if au.startswith("https://") and au not in abs_images:
            abs_images.append(au)
        if len(abs_images) >= 6:
            break

    if not title:
        raise HTTPException(status_code=422, detail="Couldn't read a product on that page — enter the details manually")

    return {
        "ok": True,
        "sourceUrl": final_url,
        "retailer": urlparse(final_url).hostname or "",
        "title": title[:500],
        "description": description[:3000],
        "price": price,
        "brand": (found.get("brand") or "").strip() or None,
        "category": (found.get("category") or "").strip() or None,
        "images": abs_images,
    }


class ImportPhotosIn(BaseModel):
    urls: list[str] = Field(..., max_length=4)


@router.post("/items/{item_id}/import-photos", status_code=status.HTTP_201_CREATED)
async def import_photos(
    item_id: str,
    payload: ImportPhotosIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Pull the source page's product images onto the draft. Same validation
    and storage path as direct uploads — a photo is a photo once it's ours."""
    rate_limit_or_429("marketplace-import", f"u:{current_user.id}")
    item = _get_own_item(item_id, current_user, db)
    photos = list(item.photos or [])
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    added = 0
    for url in payload.urls:
        if len(photos) >= MAX_PHOTOS:
            break
        try:
            data, _final, ctype = await _fetch_public(url, MAX_IMPORT_IMAGE_BYTES, "image/*")
        except HTTPException:
            continue  # one dead image never sinks the batch
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(ctype.split(";")[0].strip())
        if ext is None or len(data) < 1024 or len(data) > MAX_PHOTO_BYTES:
            continue
        fname = f"{item.id}-{uuidlib.uuid4().hex[:10]}{ext}"
        with open(os.path.join(UPLOAD_DIR, fname), "wb") as fh:
            fh.write(data)
        photos.append(f"/api/v1/marketplace/photos/{fname}")
        added += 1
    if added:
        item.photos = photos
        db.commit()
    return {"ok": True, "photos": photos, "count": len(photos), "imported": added}


# ─── feed likes — the ranking fuel ─────────────────────────────────────────
# Owner directive 2026-12-31: rankings by likes. Same generic target shape as
# comments — one table serves items and deals. Likes are first-class because
# they feed ranking, not just decoration: the count is public proof and the
# toggle is the user's vote.

def _ensure_feed_likes_table(db: Session) -> None:
    from sqlalchemy import text as _t
    db.execute(_t("""
        CREATE TABLE IF NOT EXISTS feed_likes (
            id UUID PRIMARY KEY,
            target_type VARCHAR(10) NOT NULL,
            target_id VARCHAR(64) NOT NULL,
            user_id UUID REFERENCES users(id),
            created_at TIMESTAMP NOT NULL DEFAULT NOW()
        )
    """))
    db.execute(_t("CREATE UNIQUE INDEX IF NOT EXISTS ux_feed_likes_user_target ON feed_likes (target_type, target_id, user_id)"))
    db.execute(_t("CREATE INDEX IF NOT EXISTS ix_feed_likes_target ON feed_likes (target_type, target_id)"))
    db.commit()


@router.get("/feed-likes")
def get_feed_likes(target_type: str, target_id: str, db: Session = Depends(get_db)):
    """Public counts — like tallies are social proof, visible to everyone."""
    if target_type not in ("item", "deal"):
        raise HTTPException(status_code=422, detail="target_type must be item or deal")
    _ensure_feed_likes_table(db)
    from sqlalchemy import text as _t
    count = db.execute(_t(
        "SELECT COUNT(*) FROM feed_likes WHERE target_type = :tt AND target_id = :tid"
    ), {"tt": target_type, "tid": target_id}).scalar() or 0
    return {"count": count}


class FeedTargetRef(BaseModel):
    target_type: str = Field(..., pattern="^(item|deal)$")
    target_id: str = Field(..., min_length=4, max_length=64)


@router.post("/feed-likes/toggle")
def toggle_feed_like(
    payload: FeedTargetRef,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("feed-comment", f"u:{current_user.id}")  # same budget class — social writes
    _ensure_feed_likes_table(db)
    from sqlalchemy import text as _t
    existing = db.execute(_t(
        "SELECT id FROM feed_likes WHERE target_type = :tt AND target_id = :tid AND user_id = :uid"
    ), {"tt": payload.target_type, "tid": payload.target_id, "uid": current_user.id}).first()
    if existing:
        db.execute(_t("DELETE FROM feed_likes WHERE id = :id"), {"id": existing[0]})
        db.commit()
        liked = False
    else:
        db.execute(_t("""
            INSERT INTO feed_likes (id, target_type, target_id, user_id, created_at)
            VALUES (:id, :tt, :tid, :uid, NOW())
        """), {"id": uuidlib.uuid4(), "tt": payload.target_type, "tid": payload.target_id, "uid": current_user.id})
        db.commit()
        liked = True
    count = db.execute(_t(
        "SELECT COUNT(*) FROM feed_likes WHERE target_type = :tt AND target_id = :tid"
    ), {"tt": payload.target_type, "tid": payload.target_id}).scalar() or 0
    return {"ok": True, "liked": liked, "count": count}


# ─── the web lens — scan anything, know its worth ──────────────────────────
# Owner discovery 2026-12-31: /lens was linked sitewide but never existed on
# web — the comps brain was locked behind extension-scoped tokens. This is the
# web front door onto the SAME shared snapshot pool: one upstream pull serves
# extension, marketplace price-checks and web lens queries alike, so the quota
# cost of a curious visitor is usually zero.

class LensQueryIn(BaseModel):
    query: str = Field(..., min_length=3, max_length=300)
    condition: Optional[str] = Field(None, max_length=20)


@router.post("/lens")
async def web_lens_query(
    payload: LensQueryIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Type what you're looking at — the oracle answers with real sold comps:
    median, range, count, velocity, and sample rows. Cache-first through the
    shared pool; the quota governor decides whether a fresh upstream pull is
    allowed at all."""
    rate_limit_or_429("lens-query", f"u:{current_user.id}")
    query = payload.query.strip()
    cond = (payload.condition or "unknown").strip()
    if cond not in VALID_CONDITIONS | {"unknown", "mixed"}:
        cond = "unknown"

    from app.services.comp_service import query_hash
    from app.db.models import CompSnapshot
    now = datetime.utcnow()
    qhash = query_hash(query) if cond in ("", "unknown", "mixed") else query_hash(f"{query} ::condition:{cond}")
    snapshot = db.query(CompSnapshot).filter(CompSnapshot.query_hash == qhash).first()
    fresh = snapshot is not None and snapshot.expires_at and snapshot.expires_at > now
    cache_state = "hit" if fresh else "miss"
    stale = False
    if not fresh:
        from app.routers.extension import _fetch_and_store_snapshot
        try:
            snapshot = await _fetch_and_store_snapshot(db, query, condition=cond, consumer="web-lens")
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("web lens fetch failed: %s", e)
            if snapshot is not None and snapshot.stats:
                # stale-while-error: last known truth beats a blank failure,
                # honestly flagged — the UI says when this data is from
                stale = True
            else:
                raise HTTPException(status_code=502, detail="The oracle is unreachable right now — try again shortly")

    stats = dict(snapshot.stats or {})
    return {
        "ok": True,
        "cache": "stale" if stale else cache_state,
        "stale": stale,
        "asOf": snapshot.fetched_at.isoformat() + "Z" if snapshot.fetched_at else None,
        "query": query,
        "stats": stats,
        "sampleComps": snapshot.sample_comps or [],
        "negative": bool(snapshot.negative),
    }


@router.get("/feed-likes/batch")
def batch_feed_likes(target_type: str, target_ids: str, db: Session = Depends(get_db)):
    """One-shot like counts (with recency splits) for a set of feed cards —
    the hot rail can't afford per-card roundtrips. target_ids is a comma-
    separated list, capped at 60. Returns counts + last-24h counts so the
    client can score momentum ('hot' is velocity, not totals)."""
    if target_type not in ("item", "deal"):
        raise HTTPException(status_code=422, detail="target_type must be item or deal")
    ids = [x.strip() for x in target_ids.split(",") if x.strip()][:60]
    if not ids:
        return {"counts": {}}
    _ensure_feed_likes_table(db)
    from sqlalchemy import text as _t
    params = {f"id{i}": v for i, v in enumerate(ids)}
    in_clause = ", ".join(f":id{i}" for i in range(len(params)))
    rows = db.execute(_t(f"""
        SELECT target_id,
               COUNT(*) AS total,
               COUNT(*) FILTER (WHERE created_at > NOW() - INTERVAL '24 hours') AS recent
        FROM feed_likes
        WHERE target_type = :tt AND target_id IN ({in_clause})
        GROUP BY target_id
    """), {**params, "tt": target_type}).mappings().all()
    return {"counts": {r["target_id"]: {"total": r["total"], "recent": r["recent"]} for r in rows}}


@router.get("/feed-comments/batch")
def batch_feed_comments(target_type: str, target_ids: str, db: Session = Depends(get_db)):
    """One-shot published-comment counts for a set of feed cards — same
    anti-N+1 contract as the likes batch. Without it every visible card
    fires its own count query on mount (the 2027-01-01 pool incident's
    traffic amplifier). target_ids comma-separated, capped at 60."""
    if target_type not in ("item", "deal"):
        raise HTTPException(status_code=422, detail="target_type must be item or deal")
    ids = [x.strip() for x in target_ids.split(",") if x.strip()][:60]
    if not ids:
        return {"counts": {}}
    _ensure_feed_comments_table(db)
    from sqlalchemy import text as _t
    params = {f"id{i}": v for i, v in enumerate(ids)}
    in_clause = ", ".join(f":id{i}" for i in range(len(params)))
    rows = db.execute(_t(f"""
        SELECT target_id, COUNT(*) AS total
        FROM feed_comments
        WHERE target_type = :tt AND target_id IN ({in_clause}) AND status = 'published'
        GROUP BY target_id
    """), {**params, "tt": target_type}).mappings().all()
    return {"counts": {r["target_id"]: r["total"] for r in rows}}
