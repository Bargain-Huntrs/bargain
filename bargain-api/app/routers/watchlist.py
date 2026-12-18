from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from app.core.rate_limit import rate_limit_or_429
from app.db.session import get_db
from app.db.models import User, WatchlistItem
from app.routers.auth import get_current_user
from app.services.watchlist_service import (
    refresh_watchlist_item_price,
    validate_public_retailer_url,
)

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])


class WatchlistCreate(BaseModel):
    item_name: str
    retailer_url: str
    target_price: float | None = None


@router.get("", response_model=List[dict])
async def list_watchlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(WatchlistItem).filter(WatchlistItem.user_id == current_user.id).all()
    return [
        {
            "id": str(item.id),
            "item_name": item.item_name,
            "target_price": float(item.target_price) if item.target_price else None,
            "current_price": float(item.current_price) if item.current_price else None,
            "retailers": item.retailers or [],
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in items
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_watchlist_item(
    body: WatchlistCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("watchlist-add", f"user:{current_user.id}")

    # Security: validate URL against SSRF before any server-side fetch.
    retailer_url = await validate_public_retailer_url(body.retailer_url)

    # Enforce watchlist limit for free users (10 items max)
    tier = (current_user.subscription_tier or "free").lower()
    if tier == "free":
        count = db.query(WatchlistItem).filter(WatchlistItem.user_id == current_user.id).count()
        if count >= 10:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Free plan limited to 10 watchlist items. Upgrade to Hunter for unlimited.",
            )

    item = WatchlistItem(
        user_id=current_user.id,
        item_name=body.item_name,
        target_price=Decimal(str(body.target_price)) if body.target_price else None,
        current_price=None,
        retailers=[{"url": retailer_url, "price": None}],
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    price, _ = await refresh_watchlist_item_price(db, item, user=current_user, url=retailer_url)

    return {
        "id": str(item.id),
        "item_name": item.item_name,
        "target_price": float(item.target_price) if item.target_price else None,
        "current_price": float(item.current_price) if item.current_price else None,
    }


@router.post("/{item_id}/refresh")
async def refresh_watchlist_item(
    item_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(WatchlistItem).filter(
        WatchlistItem.id == item_id,
        WatchlistItem.user_id == current_user.id,
    ).first()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    rate_limit_or_429("watchlist-refresh", f"user:{current_user.id}")

    retailers = item.retailers or []
    if not retailers:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No retailer URL")

    url = await validate_public_retailer_url(retailers[0].get("url") or "")
    price, _ = await refresh_watchlist_item_price(db, item, user=current_user, url=url)

    return {
        "id": str(item.id),
        "item_name": item.item_name,
        "current_price": float(item.current_price) if item.current_price else None,
        "target_price": float(item.target_price) if item.target_price else None,
    }


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_watchlist_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(WatchlistItem).filter(
        WatchlistItem.id == item_id,
        WatchlistItem.user_id == current_user.id,
    ).first()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    db.delete(item)
    db.commit()
    return None
