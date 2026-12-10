"""Public media proxy — rehosts deal product images through our own domain.

Retailer CDNs (Amazon, Walmart, ...) block social crawlers and even direct
verification fetches, so passing retailer image URLs to Buffer/Facebook/
Instagram silently fails and posts go out text-only or get skipped on
image-required channels. This endpoint fetches the image server-side with
browser-like headers and re-serves it from api.bargainhuntrs.com, which any
crawler can fetch.

Security: images are looked up by deal UUID from our own database — there is
no arbitrary-URL passthrough, so this cannot be abused as an open proxy.
"""

import hashlib
import logging
import os
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import ArbitrageDeal

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/media", tags=["media"])

CACHE_DIR = Path(os.getenv("DEAL_IMAGE_CACHE_DIR", "/tmp/deal-image-cache"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)

MAX_BYTES = 12 * 1024 * 1024  # 12MB hard cap
FETCH_TIMEOUT = 15.0

# Browser-like headers so retailer CDNs serve the image instead of a 403/bot page
FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "image/webp,image/png,image/jpeg,image/*;q=0.8,*/*;q=0.5",
    "Accept-Language": "en-US,en;q=0.9",
}

_ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
}

_EXT_BY_TYPE = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

CACHE_HEADERS = {
    # Product images are immutable per deal — let crawlers and edge cache hard
    "Cache-Control": "public, max-age=86400, immutable",
}


def _cache_key(deal_id: str, url: str) -> str:
    return hashlib.sha256(f"{deal_id}:{url}".encode()).hexdigest()[:32]


def _find_cached(key: str) -> Path | None:
    for ext in _EXT_BY_TYPE.values():
        p = CACHE_DIR / f"{key}{ext}"
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


@router.get("/deal-image/{deal_id}")
async def deal_image(deal_id: str, db: Session = Depends(get_db)):
    """Serve a deal's product image, fetched server-side and cached on disk."""
    deal = db.query(ArbitrageDeal).filter(ArbitrageDeal.id == deal_id).first()
    if not deal or not deal.image_url:
        raise HTTPException(status_code=404, detail="Image not found")

    url = (deal.image_url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=404, detail="Image not found")

    key = _cache_key(deal_id, url)
    cached = _find_cached(key)
    if cached:
        return FileResponse(
            cached,
            media_type=_media_type_for(cached),
            headers=CACHE_HEADERS,
        )

    try:
        async with httpx.AsyncClient(
            timeout=FETCH_TIMEOUT,
            follow_redirects=True,
            headers=FETCH_HEADERS,
        ) as client:
            async with client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    raise HTTPException(status_code=404, detail="Image not found")
                ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
                if ctype not in _ALLOWED_CONTENT_TYPES:
                    raise HTTPException(status_code=404, detail="Image not found")
                chunks = []
                total = 0
                async for chunk in resp.aiter_bytes(65536):
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise HTTPException(status_code=404, detail="Image not found")
                    chunks.append(chunk)
    except httpx.HTTPError as e:
        logger.warning(f"deal-image fetch failed for {deal_id}: {e}")
        raise HTTPException(status_code=404, detail="Image not found")

    data = b"".join(chunks)
    if len(data) < 200:  # degenerate/error payloads
        raise HTTPException(status_code=404, detail="Image not found")

    ext = _EXT_BY_TYPE[ctype]
    out = CACHE_DIR / f"{key}{ext}"
    out.write_bytes(data)

    return Response(content=data, media_type=ctype, headers=CACHE_HEADERS)


def _media_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    for ctype, e in _EXT_BY_TYPE.items():
        if e == ext:
            return ctype
    return "image/jpeg"


def proxied_image_url(image_url: str | None, deal_id: str | None) -> str | None:
    """Rewrite a retailer CDN image URL to our proxy URL when a deal_id exists.

    Returns the original URL unchanged when no deal_id is available or the
    input is empty — callers can use this unconditionally.
    """
    if not image_url or not deal_id:
        return image_url
    return f"https://api.bargainhuntrs.com/api/v1/media/deal-image/{deal_id}"
