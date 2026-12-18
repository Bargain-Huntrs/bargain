"""
Coupon API Router

Endpoints for browsing, searching, scraping, and applying coupon codes.
"""

import hashlib
import html
import os
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, Request, status, Header
from pydantic import BaseModel, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from datetime import datetime, timedelta, timezone

from app.db.session import get_db
from app.db.models import User, CouponCode, ArbitrageDeal
from app.routers.auth import get_current_user
from app.core.rate_limit import rate_limit_or_429, request_ip
from app.services import impact_api
from app.services.coupon_scraper import (
    scrape_all_coupons,
    ScrapedCoupon,
    calculate_discounted_price,
    is_coupon_source_configured,
)
from app.services.arbitrage import apply_coupon_to_opportunity, ArbitrageOpportunity
from app.services.profit_calculator import calculate_profit, Platform, ProductCategory
from app.services.price_integrity import has_comp_backed_resale_math

router = APIRouter(prefix="/api/v1/coupons", tags=["coupons"])


class CouponResponse(BaseModel):
    id: str
    code: str
    retailer: str
    title: str
    description: Optional[str] = None
    discount_type: str
    discount_value: float
    min_purchase: Optional[float] = None
    max_discount: Optional[float] = None
    category: Optional[str] = None
    product_url: Optional[str] = None
    source: str
    source_url: Optional[str] = None
    expires_at: Optional[str] = None
    verified: bool
    times_used: int
    success_count: int
    status: str
    scraped_at: str
    submitted_by: Optional[str] = None
    submitted_at: Optional[str] = None


class ScrapeRequest(BaseModel):
    retailers: Optional[List[str]] = None  # None = all known retailers


class ScrapeResponse(BaseModel):
    scraped: int
    saved: int
    errors: int


class ApplyCouponRequest(BaseModel):
    deal_id: UUID
    coupon_id: UUID


class SubmitCouponRequest(BaseModel):
    code: str
    retailer: str
    title: str
    description: Optional[str] = None
    discount_type: str = "percentage"  # percentage, fixed, free_shipping
    discount_value: float = 0
    min_purchase: Optional[float] = None
    max_discount: Optional[float] = None
    category: Optional[str] = None
    product_url: Optional[str] = None
    expires_at: Optional[str] = None  # ISO date string

    @field_validator("code")
    @classmethod
    def valid_code(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Coupon code is required")
        if len(v) > 100:
            raise ValueError("Coupon code must be at most 100 characters")
        if any(ch.isspace() for ch in v):
            raise ValueError("Coupon code cannot contain whitespace")
        return v

    @field_validator("retailer")
    @classmethod
    def valid_retailer(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Retailer is required")
        if len(v) > 100:
            raise ValueError("Retailer must be at most 100 characters")
        return v

    @field_validator("title")
    @classmethod
    def valid_title(cls, v):
        v = (v or "").strip()
        if not v:
            raise ValueError("Title is required")
        if len(v) > 500:
            raise ValueError("Title must be at most 500 characters")
        return v

    @field_validator("description")
    @classmethod
    def valid_description(cls, v):
        if v is None:
            return v
        v = v.strip()
        if len(v) > 5000:
            raise ValueError("Description must be at most 5000 characters")
        return v or None

    @field_validator("discount_type")
    @classmethod
    def valid_discount_type(cls, v):
        if v not in {"percentage", "fixed", "free_shipping"}:
            raise ValueError("Discount type must be percentage, fixed, or free_shipping")
        return v

    @field_validator("discount_value", "min_purchase", "max_discount")
    @classmethod
    def valid_money_amount(cls, v):
        if v is None:
            return v
        import math
        if not math.isfinite(v) or v < 0 or v > 100_000:
            raise ValueError("Discount amounts must be between 0 and 100,000")
        return v

    @field_validator("category")
    @classmethod
    def valid_category(cls, v):
        if v is None:
            return v
        v = v.strip()
        if len(v) > 100:
            raise ValueError("Category must be at most 100 characters")
        return v or None

    @field_validator("product_url")
    @classmethod
    def valid_product_url(cls, v):
        if v is None:
            return v
        v = v.strip()
        if not v:
            return None
        from urllib.parse import urlparse
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Product URL must start with http:// or https://")
        if len(v) > 1000:
            raise ValueError("Product URL must be at most 1000 characters")
        return v


class AppliedCouponResponse(BaseModel):
    deal_id: str
    original_buy_price: float
    effective_buy_price: float
    coupon_code: str
    coupon_discount: float
    original_net_profit: Optional[float] = None
    new_net_profit: Optional[float] = None
    original_roi: Optional[float] = None
    new_roi: Optional[float] = None
    resale_math_source: str = "none"


# ─── Endpoints ──────────────────────────────────────────────────────────────

_coupon_feedback_ensured = False


def _ensure_coupon_feedback_schema(db: Session) -> None:
    """Lazy dedup table for public coupon feedback (same pattern as dead reports)."""
    global _coupon_feedback_ensured
    if _coupon_feedback_ensured:
        return
    try:
        db.execute(text(
            """CREATE TABLE IF NOT EXISTS coupon_feedback_reports (
                coupon_id UUID NOT NULL,
                reporter_key VARCHAR(64) NOT NULL,
                worked BOOLEAN NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                CONSTRAINT pk_coupon_feedback_reports PRIMARY KEY (coupon_id, reporter_key)
            )"""
        ))
        db.commit()
    except Exception:
        db.rollback()
    _coupon_feedback_ensured = True


def _record_coupon_feedback(db: Session, coupon_id: UUID, reporter_key: str, worked: bool) -> bool:
    """Insert one feedback row per reporter; False means a repeat report."""
    result = db.execute(text(
        """INSERT INTO coupon_feedback_reports (coupon_id, reporter_key, worked)
           VALUES (:coupon_id, :reporter_key, :worked)
           ON CONFLICT DO NOTHING"""
    ), {"coupon_id": str(coupon_id), "reporter_key": reporter_key, "worked": worked})
    return getattr(result, "rowcount", 0) == 1


@router.get("/status", response_model=dict)
async def coupon_source_status(
    current_user: User = Depends(get_current_user),
):
    """Check if a real coupon data source is configured.
    
    Returns whether the Impact affiliate network API is configured.
    When not configured, the coupons page should show a "coming soon"
    message instead of fake/generated codes.
    """
    impact_configured = impact_api.is_configured()
    return {
        # Public RSS feeds are always a source, but they are not Impact and
        # must not be reported as though the affiliate-network integration is
        # active. Only explicit codes extracted from feed text are shown.
        "configured": True,
        "impact_configured": impact_configured,
        "source": "impact+public_rss" if impact_configured else "public_rss",
        "message": (
            "Explicit coupon codes from the Impact affiliate network and public deal feeds"
            if impact_configured
            else "Explicit coupon codes from public deal feeds; Impact affiliate-network integration is not configured."
        ),
    }


# Legacy RSS ingestion briefly manufactured SEE_SITE placeholder rows for
# feed items that mentioned a coupon without exposing the actual code. Those
# rows are not redeemable coupon codes and must never surface as if they were.
_PLACEHOLDER_CODES = ("SEE_SITE",)


def _without_placeholder_coupons(query):
    return query.filter(~CouponCode.code.in_(_PLACEHOLDER_CODES))


def _expire_placeholder_coupons(db: Session) -> None:
    """Disable legacy manufactured placeholders when a scrape runs."""
    db.query(CouponCode).filter(CouponCode.code.in_(_PLACEHOLDER_CODES)).update(
        {"status": "expired"}, synchronize_session=False
    )


@router.get("/public", response_model=List[CouponResponse])
async def list_public_coupons(
    retailer: Optional[str] = Query(None, description="Filter by retailer"),
    category: Optional[str] = Query(None, description="Filter by category"),
    verified_only: bool = Query(False, description="Only verified coupons"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: Session = Depends(get_db),
):
    """Public coupon feed — no authentication required."""
    query = _without_placeholder_coupons(
        db.query(CouponCode).filter(CouponCode.status == "active")
    )
    query = query.filter(
        (CouponCode.expires_at.is_(None)) | (CouponCode.expires_at > datetime.utcnow())
    )

    if retailer:
        query = query.filter(CouponCode.retailer == retailer.lower())
    if category:
        query = query.filter(CouponCode.category == category.lower())
    if verified_only:
        query = query.filter(CouponCode.verified == True)

    query = query.order_by(CouponCode.scraped_at.desc())
    coupons = query.offset(offset).limit(limit).all()
    return [_coupon_to_response(c) for c in coupons]


@router.post("/public/{coupon_id}/feedback", response_model=dict)
async def coupon_feedback(
    coupon_id: UUID,
    body: dict,
    request: Request,
    db: Session = Depends(get_db),
):
    """Crowd verification: 'did this code work?' — public, no auth.

    Success votes bump success_count; failures bump fail_count. Codes with
    enough votes and a bad success rate get auto-expired so dead codes stop
    surfacing — the #1 complaint pattern on competitor deal apps.
    """
    coupon = db.query(CouponCode).filter(CouponCode.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    ip = request_ip(request)
    rate_limit_or_429("coupon-feedback", ip)
    worked = bool(body.get("worked"))

    _ensure_coupon_feedback_schema(db)
    reporter_key = hashlib.sha256(ip.encode("utf-8")).hexdigest()
    try:
        counted = _record_coupon_feedback(db, coupon_id, reporter_key, worked)
    except Exception:
        # Dedup infrastructure must not break public feedback; fall back to
        # the legacy count behavior rather than returning a 500.
        db.rollback()
        counted = True

    if counted:
        if worked:
            coupon.success_count = (coupon.success_count or 0) + 1
        else:
            coupon.fail_count = (coupon.fail_count or 0) + 1

    total = (coupon.success_count or 0) + (coupon.fail_count or 0)
    success_rate = (coupon.success_count or 0) / total if total else 0
    # "Verified" is a crowd-confidence signal, not a one-vote or admin-approval
    # flag: require multiple positive reports and a strong success rate.
    if (coupon.success_count or 0) >= 3 and success_rate >= 0.7:
        coupon.verified = True
        coupon.verified_at = datetime.utcnow()
    elif total >= 5 and success_rate < 0.5:
        coupon.verified = False
        coupon.verified_at = None
    # Auto-expire: at least 5 votes and <30% success rate.
    if total >= 5 and success_rate < 0.3:
        coupon.status = "expired"

    db.commit()
    return {
        "success_rate": round((coupon.success_count or 0) / total, 2) if total else None,
        "votes": total,
        "status": coupon.status,
        "counted": counted,
    }


@router.get("/public/retailers", response_model=List[str])
async def get_public_coupon_retailers(
    db: Session = Depends(get_db),
):
    """Get list of retailers that have active coupons — public, no auth."""
    retailers = (
        db.query(CouponCode.retailer)
        .filter(CouponCode.status == "active")
        .filter(~CouponCode.code.in_(_PLACEHOLDER_CODES))
        .distinct()
        .all()
    )
    return [r[0] for r in retailers if r[0]]


@router.get("", response_model=List[CouponResponse])
async def list_coupons(
    retailer: Optional[str] = Query(None, description="Filter by retailer"),
    category: Optional[str] = Query(None, description="Filter by category"),
    discount_type: Optional[str] = Query(None, description="percentage, fixed, free_shipping"),
    verified_only: bool = Query(False, description="Only verified coupons"),
    active_only: bool = Query(True, description="Only active (non-expired) coupons"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List coupon codes with optional filters."""
    query = _without_placeholder_coupons(db.query(CouponCode))

    if retailer:
        query = query.filter(CouponCode.retailer == retailer.lower())
    if category:
        query = query.filter(CouponCode.category == category.lower())
    if discount_type:
        query = query.filter(CouponCode.discount_type == discount_type)
    if verified_only:
        query = query.filter(CouponCode.verified == True)
    if active_only:
        query = query.filter(CouponCode.status == "active")
        # Filter out expired
        query = query.filter(
            (CouponCode.expires_at.is_(None)) | (CouponCode.expires_at > datetime.utcnow())
        )

    query = query.order_by(CouponCode.scraped_at.desc())
    coupons = query.offset(offset).limit(limit).all()

    return [_coupon_to_response(c) for c in coupons]


@router.get("/search", response_model=List[CouponResponse])
async def search_coupons(
    q: str = Query(..., min_length=2, description="Search query"),
    retailer: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search coupons by title, description, or code."""
    query = db.query(CouponCode).filter(
        (CouponCode.title.ilike(f"%{q}%")) |
        (CouponCode.description.ilike(f"%{q}%")) |
        (CouponCode.code.ilike(f"%{q}%"))
    )

    if retailer:
        query = query.filter(CouponCode.retailer == retailer.lower())

    query = query.filter(CouponCode.status == "active")
    query = _without_placeholder_coupons(query)
    query = query.order_by(CouponCode.scraped_at.desc())
    coupons = query.limit(limit).all()

    return [_coupon_to_response(c) for c in coupons]


@router.get("/retailers", response_model=List[str])
async def list_retailers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all retailers that have coupons available."""
    retailers = (
        db.query(CouponCode.retailer)
        .filter(CouponCode.status == "active")
        .filter(~CouponCode.code.in_(_PLACEHOLDER_CODES))
        .distinct()
        .all()
    )
    return [r[0] for r in retailers if r[0]]


@router.get("/pending", response_model=List[CouponResponse])
async def list_pending_coupons(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List pending user-submitted coupons. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required.")

    coupons = (
        db.query(CouponCode)
        .filter(CouponCode.status == "pending")
        .order_by(CouponCode.submitted_at.desc())
        .all()
    )
    return [_coupon_to_response(c) for c in coupons]


@router.get("/{coupon_id}", response_model=CouponResponse)
async def get_coupon(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific coupon by ID."""
    coupon = db.query(CouponCode).filter(CouponCode.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    return _coupon_to_response(coupon)


@router.post("/scrape/public", response_model=ScrapeResponse)
async def trigger_scrape_public(
    db: Session = Depends(get_db),
    x_cron_secret: Optional[str] = Header(None),
):
    """Public endpoint to scrape coupons — protected by cron secret.

    Fetches real promo codes from the Impact affiliate network API.
    """
    expected = os.getenv("SCRAPE_CRON_SECRET")
    if not expected or x_cron_secret != expected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing cron secret.",
        )

    if not is_coupon_source_configured():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coupon scraping is not configured. Set IMPACT_ACCOUNT_SID and IMPACT_AUTH_TOKEN env vars.",
        )

    _expire_placeholder_coupons(db)
    try:
        scraped_coupons = await scrape_all_coupons()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scrape failed: {str(e)}",
        )

    saved = 0
    errors = 0

    for sc in scraped_coupons:
        try:
            _upsert_coupon(db, sc)
            saved += 1
        except Exception:
            errors += 1

    db.commit()

    # Mark expired coupons
    db.query(CouponCode).filter(
        CouponCode.expires_at < datetime.utcnow(),
        CouponCode.status == "active",
    ).update({"status": "expired"})
    db.commit()

    return ScrapeResponse(scraped=len(scraped_coupons), saved=saved, errors=errors)


@router.post("/scrape", response_model=ScrapeResponse)
async def trigger_scrape(
    background_tasks: BackgroundTasks,
    body: ScrapeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trigger a coupon scrape across all sources.

    Fetches real promo codes from the Impact affiliate network API.
    Returns 400 if Impact is not configured.
    """
    if not is_coupon_source_configured():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coupon scraping is not configured. Set IMPACT_ACCOUNT_SID and IMPACT_AUTH_TOKEN env vars to fetch real promo codes from the Impact affiliate network.",
        )

    rate_limit_or_429("coupon-scrape", request_ip(request))
    _expire_placeholder_coupons(db)
    try:
        scraped_coupons = await scrape_all_coupons(retailers=body.retailers)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scrape failed: {str(e)}",
        )

    saved = 0
    errors = 0

    for sc in scraped_coupons:
        try:
            _upsert_coupon(db, sc)
            saved += 1
        except Exception:
            errors += 1

    db.commit()

    # Mark expired coupons
    db.query(CouponCode).filter(
        CouponCode.expires_at < datetime.utcnow(),
        CouponCode.status == "active",
    ).update({"status": "expired"})
    db.commit()

    return ScrapeResponse(scraped=len(scraped_coupons), saved=saved, errors=errors)


@router.post("/apply", response_model=AppliedCouponResponse)
async def apply_coupon_to_deal(
    body: ApplyCouponRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Apply a coupon to an existing arbitrage deal and see the improved profit.

    This recalculates the deal's profit with the coupon-discounted buy price.
    """
    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == body.deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    coupon = db.query(CouponCode).filter(CouponCode.id == body.coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    if coupon.status != "active":
        raise HTTPException(status_code=400, detail="Coupon is not active")

    if coupon.expires_at and coupon.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Coupon has expired")

    # Check retailer match
    if coupon.retailer.lower() not in (deal.buy_platform or "amazon").lower():
        raise HTTPException(
            status_code=400,
            detail=f"Coupon is for {coupon.retailer}, deal is from {deal.buy_platform}",
        )

    original_price = deal.buy_price
    scraped = ScrapedCoupon(
        code=coupon.code,
        retailer=coupon.retailer,
        title=coupon.title,
        discount_type=coupon.discount_type,
        discount_value=coupon.discount_value or Decimal("0"),
        min_purchase=coupon.min_purchase,
        max_discount=coupon.max_discount,
    )

    effective_price, discount = calculate_discounted_price(original_price, scraped)

    if discount <= 0:
        raise HTTPException(status_code=400, detail="Coupon does not provide a discount for this deal")

    # Recalculate resale profit only for rows whose sell price really is an
    # eBay sold-comp estimate. Most feed rows are consumer discounts: their
    # internal spread is shopper savings, not proof of resale margin.
    resale_math = has_comp_backed_resale_math(deal)
    new_profit = None
    if resale_math:
        from app.services.arbitrage import _map_category
        category = _map_category(deal.category or "")
        new_profit = calculate_profit(
            buy_price=effective_price,
            sell_price=deal.sell_price,
            sell_platform=Platform.EBAY,
            category=category,
        )

    # Update coupon usage stats
    coupon.times_used = (coupon.times_used or 0) + 1
    db.commit()

    return AppliedCouponResponse(
        deal_id=str(deal.id),
        original_buy_price=float(original_price),
        effective_buy_price=float(effective_price),
        coupon_code=coupon.code,
        coupon_discount=float(discount),
        original_net_profit=float(deal.net_profit) if resale_math and deal.net_profit else None,
        new_net_profit=float(new_profit.net_profit) if new_profit else None,
        original_roi=float(deal.roi) if resale_math and deal.roi else None,
        new_roi=float(new_profit.roi) if new_profit else None,
        resale_math_source="ebay_comp_backed" if resale_math else "none",
    )


@router.get("/deal/{deal_id}/best", response_model=List[CouponResponse])
async def find_best_coupons_for_deal(
    deal_id: UUID,
    limit: int = Query(5, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Find the best coupons applicable to a specific arbitrage deal."""
    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Find coupons for the deal's buy platform
    retailer = (deal.buy_platform or "amazon").lower()

    query = db.query(CouponCode).filter(
        CouponCode.retailer == retailer,
        CouponCode.status == "active",
        (CouponCode.expires_at.is_(None)) | (CouponCode.expires_at > datetime.utcnow()),
    )

    # Filter by category if deal has one
    if deal.category:
        query = query.filter(
            (CouponCode.category.is_(None)) | (CouponCode.category == deal.category.lower())
        )

    coupons = query.order_by(CouponCode.discount_value.desc()).limit(limit).all()

    return [_coupon_to_response(c) for c in coupons]


@router.get("/deal/{deal_id}/best/public", response_model=List[CouponResponse])
async def find_best_coupons_for_deal_public(
    deal_id: UUID,
    limit: int = Query(5, le=20),
    db: Session = Depends(get_db),
):
    """Public endpoint — find best coupons for a deal without auth."""
    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    retailer = (deal.buy_platform or "amazon").lower()

    query = db.query(CouponCode).filter(
        CouponCode.retailer == retailer,
        CouponCode.status == "active",
        (CouponCode.expires_at.is_(None)) | (CouponCode.expires_at > datetime.utcnow()),
    )

    if deal.category:
        query = query.filter(
            (CouponCode.category.is_(None)) | (CouponCode.category == deal.category.lower())
        )

    coupons = query.order_by(CouponCode.discount_value.desc()).limit(limit).all()
    return [_coupon_to_response(c) for c in coupons]


@router.post("/submit", response_model=CouponResponse, status_code=201)
async def submit_coupon(
    body: SubmitCouponRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Submit a coupon code as a regular user.

    User-submitted coupons are stored with status='pending' and require
    admin approval before they appear in the public feed.
    """
    rate_limit_or_429("coupon-submit", f"user:{current_user.id}")

    if body.discount_type == "percentage" and not (0 < body.discount_value <= 100):
        raise HTTPException(status_code=400, detail="Percentage discounts must be greater than 0 and at most 100")
    if body.discount_type == "fixed" and body.discount_value <= 0:
        raise HTTPException(status_code=400, detail="Fixed discounts must be greater than 0")
    if body.discount_type == "free_shipping" and body.discount_value != 0:
        raise HTTPException(status_code=400, detail="Free-shipping coupons must use a discount value of 0")

    # Check for duplicate (same code + retailer) — reject if already active
    existing = db.query(CouponCode).filter(
        CouponCode.code == body.code.strip().upper(),
        CouponCode.retailer == body.retailer.strip().lower(),
    ).first()
    if existing and existing.status in ("active", "pending"):
        raise HTTPException(status_code=409, detail="This coupon code has already been submitted")

    # Parse expiry date if provided
    expires_at = None
    if body.expires_at:
        try:
            expires_at = datetime.fromisoformat(body.expires_at.replace("Z", "+00:00"))
            if expires_at.tzinfo is not None:
                expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid expires_at format. Use ISO 8601.")

    coupon = CouponCode(
        code=body.code.strip().upper(),
        retailer=body.retailer.strip().lower(),
        title=body.title.strip()[:500],
        description=body.description,
        discount_type=body.discount_type,
        discount_value=Decimal(str(body.discount_value)),
        min_purchase=Decimal(str(body.min_purchase)) if body.min_purchase else None,
        max_discount=Decimal(str(body.max_discount)) if body.max_discount else None,
        category=body.category.lower() if body.category else None,
        product_url=body.product_url,
        source="user",
        source_url=body.product_url,
        expires_at=expires_at,
        status="pending",
        submitted_by=current_user.id,
        submitted_at=datetime.utcnow(),
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return _coupon_to_response(coupon)


@router.post("/{coupon_id}/approve", response_model=CouponResponse)
async def approve_coupon(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Approve a user-submitted coupon. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required.")

    coupon = db.query(CouponCode).filter(CouponCode.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    if coupon.status != "pending":
        raise HTTPException(status_code=400, detail=f"Coupon is not pending (status: {coupon.status})")

    coupon.status = "active"
    db.commit()
    db.refresh(coupon)
    return _coupon_to_response(coupon)


@router.post("/{coupon_id}/reject", response_model=dict)
async def reject_coupon(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Reject a user-submitted coupon. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required.")

    coupon = db.query(CouponCode).filter(CouponCode.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    if coupon.status != "pending":
        raise HTTPException(status_code=400, detail=f"Coupon is not pending (status: {coupon.status})")

    coupon.status = "expired"
    db.commit()
    return {"status": "rejected", "id": str(coupon_id)}


@router.delete("/all", response_model=dict)
async def delete_all_coupons(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete all coupons. Admin only."""
    if not getattr(current_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required.")
    count = db.query(CouponCode).count()
    db.query(CouponCode).delete()
    db.commit()
    return {"deleted": count}


@router.delete("/{coupon_id}", response_model=dict)
async def delete_coupon(
    coupon_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a coupon (mark as expired). Admin or coupon owner only."""
    coupon = db.query(CouponCode).filter(CouponCode.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    # Only admin or the user who submitted the coupon can delete
    is_admin = getattr(current_user, "is_admin", False)
    coupon_owner = getattr(coupon, "submitted_by", None)
    if not is_admin and str(coupon_owner) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to delete this coupon.")

    coupon.status = "expired"
    db.commit()

    return {"status": "deleted", "id": str(coupon_id)}


# ─── Helpers ────────────────────────────────────────────────────────────────

def _upsert_coupon(db: Session, sc: ScrapedCoupon) -> CouponCode:
    """Insert or update a scraped coupon in the database."""
    existing = db.query(CouponCode).filter(
        CouponCode.code == sc.code,
        CouponCode.retailer == sc.retailer,
    ).first()

    if existing:
        # Update existing
        existing.title = sc.title
        existing.description = sc.description
        existing.discount_type = sc.discount_type
        existing.discount_value = sc.discount_value
        existing.min_purchase = sc.min_purchase
        existing.max_discount = sc.max_discount
        existing.category = sc.category
        existing.product_url = sc.product_url
        existing.source = sc.source
        existing.source_url = sc.source_url
        existing.expires_at = sc.expires_at
        existing.scraped_at = datetime.utcnow()
        existing.status = "active"
        return existing

    coupon = CouponCode(
        code=sc.code,
        retailer=sc.retailer,
        title=sc.title,
        description=sc.description,
        discount_type=sc.discount_type,
        discount_value=sc.discount_value,
        min_purchase=sc.min_purchase,
        max_discount=sc.max_discount,
        category=sc.category,
        product_url=sc.product_url,
        source=sc.source,
        source_url=sc.source_url,
        expires_at=sc.expires_at,
        status="active",
        scraped_at=datetime.utcnow(),
    )
    db.add(coupon)
    return coupon


def _coupon_text(value):
    return html.unescape(value) if isinstance(value, str) else value


def _coupon_to_response(c: CouponCode) -> CouponResponse:
    return CouponResponse(
        id=str(c.id),
        code=c.code,
        retailer=c.retailer,
        title=_coupon_text(c.title),
        description=_coupon_text(c.description),
        discount_type=c.discount_type,
        discount_value=float(c.discount_value) if c.discount_value else 0,
        min_purchase=float(c.min_purchase) if c.min_purchase else None,
        max_discount=float(c.max_discount) if c.max_discount else None,
        category=_coupon_text(c.category),
        product_url=_coupon_text(c.product_url),
        source=c.source,
        source_url=_coupon_text(c.source_url),
        expires_at=c.expires_at.isoformat() if c.expires_at else None,
        verified=c.verified or False,
        times_used=c.times_used or 0,
        success_count=c.success_count or 0,
        status=c.status,
        scraped_at=c.scraped_at.isoformat() if c.scraped_at else "",
        submitted_by=str(c.submitted_by) if c.submitted_by else None,
        submitted_at=c.submitted_at.isoformat() if c.submitted_at else None,
    )
