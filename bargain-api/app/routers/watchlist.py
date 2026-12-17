import asyncio
import ipaddress
import socket
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from app.db.session import get_db
from app.db.models import User, WatchlistItem, PriceSnapshot
from app.routers.auth import get_current_user
from app.services.scraper import fetch_price

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])


class WatchlistCreate(BaseModel):
    item_name: str
    retailer_url: str
    target_price: float | None = None


async def validate_public_retailer_url(raw_url: str) -> str:
    """Validate a user-supplied retailer URL against SSRF abuse.

    Literal private IPs are not enough: a hostname can resolve to loopback,
    RFC1918, link-local, or cloud-metadata addresses. Resolve the host and
    require every resulting address to be globally routable. Credentials,
    non-standard ports, and redirect-following are rejected/disabled by the
    caller so a public-looking URL cannot bounce the scraper back inside.
    """
    from urllib.parse import urlparse

    parsed = urlparse((raw_url or "").strip())
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only http/https URLs are allowed.")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="URLs with embedded credentials are not allowed.")
    hostname = (parsed.hostname or "").rstrip(".").lower()
    if not hostname:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid URL — no hostname.")
    try:
        port = parsed.port
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid URL port.")
    if port not in (None, 80, 443):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only standard HTTP/HTTPS ports are allowed.")

    try:
        literal_ip = ipaddress.ip_address(hostname)
        candidates = [literal_ip]
    except ValueError:
        try:
            infos = await asyncio.to_thread(
                socket.getaddrinfo, hostname, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM
            )
        except socket.gaierror:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Retailer hostname could not be resolved.")
        candidates = []
        for info in infos:
            try:
                candidates.append(ipaddress.ip_address(info[4][0]))
            except ValueError:
                continue

    if not candidates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Retailer hostname could not be resolved.")
    if any(not ip.is_global for ip in candidates):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Internal/private IPs are not allowed.")
    return raw_url.strip()


async def _fetch_price_bounded(url: str) -> tuple[Decimal | None, str | None]:
    """Scrape a watchlist price with a hard user-facing latency budget.

    Retailer pages can hang or trigger the scraping client's retry/backoff
    chain. Without a cap, add/refresh calls were measured at 14–18s in prod —
    right at the mobile client's network timeout. A missing first price is a
    recoverable state (the row renders "no price yet" and can be refreshed);
    a timed-out mutation looks like data loss, so the mutation must win.
    """
    try:
        return await asyncio.wait_for(fetch_price(url, allow_redirects=False), timeout=8.0)
    except asyncio.TimeoutError:
        return None, None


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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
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

    price, _ = await _fetch_price_bounded(retailer_url)

    item = WatchlistItem(
        user_id=current_user.id,
        item_name=body.item_name,
        target_price=Decimal(str(body.target_price)) if body.target_price else None,
        current_price=price,
        retailers=[{"url": retailer_url, "price": float(price) if price else None}],
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    if price:
        snapshot = PriceSnapshot(
            item_id=str(item.id),
            retailer=body.retailer_url,
            price=price,
        )
        db.add(snapshot)
        db.commit()

    return {
        "id": str(item.id),
        "item_name": item.item_name,
        "target_price": float(item.target_price) if item.target_price else None,
        "current_price": float(item.current_price) if item.current_price else None,
    }


@router.post("/{item_id}/refresh")
async def refresh_watchlist_item(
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

    retailers = item.retailers or []
    if not retailers:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No retailer URL")

    url = await validate_public_retailer_url(retailers[0].get("url") or "")
    price, _ = await _fetch_price_bounded(url)
    if price is not None:
        item.current_price = price
        retailers[0]["price"] = float(price)
        item.retailers = retailers

        snapshot = PriceSnapshot(
            item_id=str(item.id),
            retailer=url,
            price=price,
        )
        db.add(snapshot)
        db.commit()
        db.refresh(item)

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
