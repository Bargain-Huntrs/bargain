"""Price-drop alerts — users watch deals, get emailed when prices drop.

Endpoints backing the watch buttons on deal pages/cards and the /watching
account page. Detection itself lives in services/price_drop_service.py and
fires from the ingestion refresh paths.
"""
import logging
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.rate_limit import rate_limit_or_429
from app.db.session import get_db
from app.db.models import ArbitrageDeal, DealWatch, PriceDropNotification, User
from app.routers.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/price-alerts", tags=["price-alerts"])

MAX_WATCHES_PER_USER = 100


class WatchCreate(BaseModel):
    deal_id: UUID
    target_price: Optional[float] = None


class WatchItem(BaseModel):
    deal_id: UUID
    target_price: Optional[float] = None
    created_at: Optional[str] = None
    title: str
    image_url: Optional[str] = None
    buy_price: Optional[float] = None
    historical_avg: Optional[float] = None
    retailer: Optional[str] = None
    deal_status: str


class WatchSettings(BaseModel):
    enabled: bool


def _watch_response(w: DealWatch, d: ArbitrageDeal) -> WatchItem:
    return WatchItem(
        deal_id=d.id,
        target_price=float(w.target_price) if w.target_price is not None else None,
        created_at=w.created_at.isoformat() if w.created_at else None,
        title=d.title,
        image_url=d.image_url,
        buy_price=float(d.buy_price) if d.buy_price is not None else None,
        historical_avg=float(d.historical_avg) if d.historical_avg is not None else None,
        retailer=getattr(d, "retailer", None) or d.buy_platform,
        deal_status=d.status,
    )


@router.get("/watching", response_model=List[WatchItem])
async def list_watches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DealWatch, ArbitrageDeal)
        .join(ArbitrageDeal, DealWatch.deal_id == ArbitrageDeal.id)
        .filter(DealWatch.user_id == current_user.id)
        .order_by(DealWatch.created_at.desc())
        .all()
    )
    return [_watch_response(w, d) for w, d in rows]


@router.get("/watching/ids", response_model=List[UUID])
async def list_watch_ids(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(DealWatch.deal_id).filter(DealWatch.user_id == current_user.id).all()
    return [r[0] for r in rows]


@router.post("/watch", status_code=status.HTTP_201_CREATED)
async def watch_deal(
    body: WatchCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("price-alert-watch", f"user:{current_user.id}")

    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == body.deal_id).first()
    if deal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    existing = (
        db.query(DealWatch)
        .filter(DealWatch.user_id == current_user.id, DealWatch.deal_id == body.deal_id)
        .first()
    )
    if existing is not None:
        # Idempotent re-watch — update target if supplied.
        if body.target_price is not None:
            existing.target_price = Decimal(str(body.target_price))
            db.commit()
        return {"watching": True, "deal_id": str(body.deal_id)}

    count = db.query(DealWatch).filter(DealWatch.user_id == current_user.id).count()
    if count >= MAX_WATCHES_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Watch limit reached ({MAX_WATCHES_PER_USER} deals). Unwatch something first.",
        )

    if body.target_price is not None and body.target_price <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Target price must be positive")

    db.add(
        DealWatch(
            user_id=current_user.id,
            deal_id=body.deal_id,
            target_price=Decimal(str(body.target_price)) if body.target_price is not None else None,
        )
    )
    db.commit()
    return {"watching": True, "deal_id": str(body.deal_id)}


@router.delete("/watch/{deal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unwatch_deal(
    deal_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    watch = (
        db.query(DealWatch)
        .filter(DealWatch.user_id == current_user.id, DealWatch.deal_id == deal_id)
        .first()
    )
    if watch is not None:
        # Notifications keep their historical watch link as a nullable
        # reference — clear it so the unwatch can never FK-block.
        db.query(PriceDropNotification).filter(
            PriceDropNotification.watch_id == watch.id
        ).update({PriceDropNotification.watch_id: None}, synchronize_session=False)
        db.delete(watch)
        db.commit()
    return None


@router.get("/settings")
async def get_settings(
    current_user: User = Depends(get_current_user),
):
    return {"enabled": getattr(current_user, "price_drop_alerts_enabled", True) is not False}


@router.put("/settings")
async def put_settings(
    body: WatchSettings,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.price_drop_alerts_enabled = bool(body.enabled)
    db.merge(current_user)
    db.commit()
    return {"enabled": bool(body.enabled)}
