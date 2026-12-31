"""BargainHuntrs Lens — reseller extension backend.

Two halves:
1. Auth pairing (/api/v1/auth/extension/*) — the extension cannot use passkeys
   at a chrome-extension:// origin, so a normal-tab connect page on
   bargainhuntrs.com registers a pairing-token hash and the extension claims
   scoped, rotating credentials by polling. Tokens minted here carry
   client=extension; sensitive account endpoints reject them.
2. Analysis (/api/v1/extension/*) — cache-first sold-comp lookups (CompsAPI),
   profit math through the existing calculate_profit() service, transparent
   deal scoring, honest match confidence, server-side monthly quotas.
"""
import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import rate_limit_or_429, request_ip
from app.db.session import get_db
from app.db.models import (
    AuthSession,
    CompSnapshot,
    ExtensionAnalysis,
    ExtensionPairingToken,
    ExtensionProduct,
    ExtensionUsageCounter,
    ProductCompLink,
    User,
)
from app.routers.auth import (
    ACCESS_TOKEN_EXPIRE_SECONDS,
    REFRESH_TOKEN_EXPIRE_DAYS,
    _hash_refresh_token,
    _user_payload,
    get_current_user,
    reject_extension_client,
)
from app.services.comp_service import (
    CompProviderError,
    build_comp_query,
    compute_stats,
    confidence_adjusted,
    CONFIDENCE_REASONS,
    deal_score,
    fallback_queries,
    fetch_compsapi,
    filter_comp_items,
    normalize_condition,
    normalize_title,
    pick_samples,
    query_hash,
    select_condition_items,
)
from app.services.profit_calculator import (
    Platform,
    ProductCategory,
    calculate_profit,
)

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)

# ─── quota policy (launch levers, spec §3) ──────────────────────────────────
TIER_FRESH_LOOKUP_QUOTA = {
    "free": 25,
    "hunter": 300,
    "pro": 1000,
    "agency": 1000,
}

PAIRING_TTL_SECONDS = 300
# Force-refresh abuse guard. Forced re-fetch is the ONLY path that bypasses
# the shared snapshot cache, so without a floor one user could burn the shared
# upstream comp budget re-pulling identical rows. Sold comps move on a
# timescale of hours, not seconds — within this window the existing snapshot
# IS the fresh data, so we serve it labeled instead of refetching, and no
# fresh-lookup credit is consumed.
FORCE_REFRESH_MIN_INTERVAL = timedelta(minutes=15)
POSITIVE_TTL = timedelta(hours=settings.COMPS_CACHE_TTL_HOURS)
NEGATIVE_TTL = timedelta(hours=settings.COMPS_NEGATIVE_TTL_HOURS)


def _hash_pairing_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _create_extension_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(seconds=ACCESS_TOKEN_EXPIRE_SECONDS)
    payload = {"sub": str(user_id), "exp": expire, "client": "extension"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _create_extension_refresh_token(user_id: str, generation: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "client": "extension",
        "jti": secrets.token_urlsafe(16),
        "gen": generation,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _decode_extension_access(token: str) -> dict:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    if payload.get("type") == "refresh" or payload.get("client") != "extension":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not an extension access token")
    return payload


def get_extension_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """Require an extension-scoped access token. Full-account tokens are not
    accepted here so a web session can't drive extension quota accounting,
    and extension tokens can't be inflated into full sessions."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    try:
        payload = _decode_extension_access(credentials.credentials)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.query(User).filter(User.id == UUID(payload["sub"])).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


# ═══ Pairing ════════════════════════════════════════════════════════════════

pairing_router = APIRouter(prefix="/api/v1/auth/extension", tags=["extension-auth"])


class PairRequest(BaseModel):
    pairing_token: str = Field(..., min_length=32, max_length=128)
    device_label: Optional[str] = Field(None, max_length=160)


class ClaimRequest(BaseModel):
    pairing_token: str = Field(..., min_length=32, max_length=128)


@pairing_router.post("/pair", status_code=status.HTTP_201_CREATED)
async def pair(
    request: Request,
    body: PairRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register a pairing token hash for the signed-in web user. Called only by
    the first-party /extension/connect page — never by the extension itself."""
    reject_extension_client(credentials)
    rate_limit_or_429("extension-pair", request_ip(request))
    row = ExtensionPairingToken(
        user_id=current_user.id,
        token_hash=_hash_pairing_token(body.pairing_token),
        device_label=body.device_label,
        expires_at=datetime.utcnow() + timedelta(seconds=PAIRING_TTL_SECONDS),
    )
    db.add(row)
    db.commit()
    return {"expires_in": PAIRING_TTL_SECONDS}


@pairing_router.post("/pair/claim")
async def pair_claim(request: Request, body: ClaimRequest, db: Session = Depends(get_db)):
    """Exchange a pairing token for scoped extension credentials. Single-use,
    5-minute expiry, heavily rate-limited. Tokens go straight to the extension
    — they are never rendered into any web page."""
    # Rate limiting is keyed per PAIRING TOKEN, not per-IP: the extension
    # polls this endpoint (with backoff) for the life of a pairing session,
    # and behind cloudflared/api-guard the IP key can be shared across
    # users — per-IP as the primary constraint let one pairing session burn
    # the budget for everyone. The token itself is the natural key: it is
    # an unguessable bearer secret, so hammering one token is self-DoS only.
    rate_limit_or_429("extension-pair-claim-token", f"pt:{_hash_pairing_token(body.pairing_token)}")
    token_hash = _hash_pairing_token(body.pairing_token)
    row = db.query(ExtensionPairingToken).filter(
        ExtensionPairingToken.token_hash == token_hash
    ).first()
    now = datetime.utcnow()
    if row is None:
        # Only UNKNOWN tokens consume the per-IP budget — this is the
        # brute-force guard. Legitimate polling of a real (or expired, or
        # already-claimed) token never touches it, so shared IPs behind
        # NATs/tunnels can't false-positive real users. Budget is small
        # because 256-bit token guesses should essentially never exist.
        rate_limit_or_429(
            "extension-pair-claim",
            request_ip(request),
            detail="Too many requests — please try again later",
        )
        raise HTTPException(status_code=404, detail="Unknown pairing token")
    if row.claimed_at is not None:
        raise HTTPException(status_code=410, detail="Pairing token already claimed")
    if row.expires_at <= now:
        raise HTTPException(status_code=410, detail="Pairing token expired — restart connect from the extension")

    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable")

    row.claimed_at = now

    refresh_token = _create_extension_refresh_token(str(user.id), generation=1)
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=_hash_refresh_token(refresh_token),
        expires_at=datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        user_agent=(request.headers.get("user-agent")[:300] if request else None),
        ip_address=(request.client.host if request and request.client else None),
        client_type="extension",
        device_label=row.device_label,
        generation=1,
    )
    db.add(session)
    db.commit()

    return {
        "accessToken": _create_extension_access_token(str(user.id)),
        "refreshToken": refresh_token,
        "expiresIn": ACCESS_TOKEN_EXPIRE_SECONDS,
        "user": _user_payload(user),
        "scope": "extension",
    }


class RefreshRequest(BaseModel):
    token: str


@pairing_router.post("/refresh")
async def extension_refresh(request: Request, body: RefreshRequest, db: Session = Depends(get_db)):
    """Rotate an extension refresh token atomically. Reuse of a rotated token
    (theft signal) revokes every extension session the user holds."""
    rate_limit_or_429("extension-refresh", request_ip(request))
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "refresh" or payload.get("client") != "extension":
            raise HTTPException(status_code=401, detail="Invalid token")
        user_uuid = UUID(payload["sub"])
    except (JWTError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.id == user_uuid).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid token")

    now = datetime.utcnow()
    token_hash = _hash_refresh_token(body.token)
    session = db.query(AuthSession).filter(
        AuthSession.user_id == user.id,
        AuthSession.refresh_token_hash == token_hash,
        AuthSession.client_type == "extension",
    ).first()

    if session is None:
        # Validly signed extension refresh token with no live session row —
        # either replay of a rotated token or a revoked one. Treat as theft
        # signal: kill all extension sessions for this user.
        db.query(AuthSession).filter(
            AuthSession.user_id == user.id,
            AuthSession.client_type == "extension",
            AuthSession.revoked_at.is_(None),
        ).update({AuthSession.revoked_at: now}, synchronize_session=False)
        db.commit()
        raise HTTPException(status_code=401, detail="Session revoked — reconnect the extension")

    if session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Session expired — reconnect the extension")

    generation = (session.generation or 0) + 1
    new_refresh = _create_extension_refresh_token(str(user.id), generation=generation)
    session.refresh_token_hash = _hash_refresh_token(new_refresh)
    session.generation = generation
    session.last_used_at = now
    db.commit()

    return {
        "accessToken": _create_extension_access_token(str(user.id)),
        "refreshToken": new_refresh,
        "expiresIn": ACCESS_TOKEN_EXPIRE_SECONDS,
    }


@pairing_router.post("/logout")
async def extension_logout(body: RefreshRequest, db: Session = Depends(get_db)):
    """Revoke one extension session server-side — the token is the capability."""
    token_hash = _hash_refresh_token(body.token)
    now = datetime.utcnow()
    db.query(AuthSession).filter(
        AuthSession.refresh_token_hash == token_hash,
        AuthSession.revoked_at.is_(None),
    ).update({AuthSession.revoked_at: now}, synchronize_session=False)
    db.commit()
    return {"success": True}


# ═══ Analysis ═══════════════════════════════════════════════════════════════

router = APIRouter(prefix="/api/v1/extension", tags=["extension"])

RETAILERS = {"walmart", "target", "best_buy"}


class ExtractedProduct(BaseModel):
    retailer: str
    canonicalUrl: str = Field(..., max_length=1200)
    retailerItemId: Optional[str] = Field(None, max_length=120)
    upc: Optional[str] = Field(None, max_length=32)
    gtin: Optional[str] = Field(None, max_length=32)
    mpn: Optional[str] = Field(None, max_length=120)
    model: Optional[str] = Field(None, max_length=120)
    brand: Optional[str] = Field(None, max_length=160)
    title: str = Field(..., min_length=4, max_length=600)
    price: Optional[float] = Field(None, ge=0, le=1_000_000)
    listPrice: Optional[float] = Field(None, ge=0, le=1_000_000)
    currency: str = "USD"
    imageUrl: Optional[str] = Field(None, max_length=1200)
    categoryHints: list[str] = Field(default_factory=list)
    condition: Optional[str] = Field(None, max_length=80)
    extractionConfidence: float = Field(0.5, ge=0, le=1)
    extractorVersion: str = Field("0.1", max_length=20)

    @field_validator("retailer")
    @classmethod
    def retailer_supported(cls, v: str) -> str:
        if v not in RETAILERS:
            raise ValueError("unsupported retailer")
        return v


class AnalyzePreferences(BaseModel):
    sell_platform: str = "ebay"
    shipping_out: float = Field(5.99, ge=0, le=500)
    tax_rate: float = Field(0.08, ge=0, le=0.25)
    force_refresh: bool = False
    custom_query: Optional[str] = Field(None, max_length=300)
    buy_price: Optional[float] = Field(None, ge=0, le=1_000_000)
    sell_price: Optional[float] = Field(None, ge=0, le=1_000_000)

    @field_validator("sell_platform")
    @classmethod
    def platform_supported(cls, v: str) -> str:
        allowed = {p.value for p in Platform if p.value in ("ebay", "stockx", "poshmark", "mercari", "amazon_fba")}
        if v not in allowed:
            raise ValueError("unsupported sell platform")
        return v


class AnalyzeRequest(BaseModel):
    product: ExtractedProduct
    preferences: AnalyzePreferences = AnalyzePreferences()
    client_analysis_id: Optional[str] = Field(None, max_length=64)


def _product_key(p: ExtractedProduct) -> str:
    if p.retailerItemId:
        return f"{p.retailer}:item:{p.retailerItemId}"
    upc = p.upc or p.gtin
    if upc:
        return f"{p.retailer}:upc:{upc}"
    digest = hashlib.sha256(p.canonicalUrl.encode("utf-8")).hexdigest()[:16]
    return f"{p.retailer}:url:{digest}"


def _period_start() -> datetime:
    now = datetime.utcnow()
    return datetime(now.year, now.month, 1)


def _period_reset() -> datetime:
    start = _period_start()
    year = start.year + (1 if start.month == 12 else 0)
    month = 1 if start.month == 12 else start.month + 1
    return datetime(year, month, 1)


def _usage_row(db: Session, user: User) -> ExtensionUsageCounter:
    start = _period_start()
    row = db.query(ExtensionUsageCounter).filter(
        ExtensionUsageCounter.user_id == user.id,
        ExtensionUsageCounter.period_start == start,
    ).first()
    if row is None:
        row = ExtensionUsageCounter(user_id=user.id, period_start=start, fresh_lookups=0, corrections=0)
        db.add(row)
        db.flush()
    return row


def _quota_payload(db: Session, user: User, usage: "ExtensionUsageCounter | None" = None) -> dict:
    tier = (user.subscription_tier or "free").lower()
    limit = TIER_FRESH_LOOKUP_QUOTA.get(tier, TIER_FRESH_LOOKUP_QUOTA["free"])
    row = usage if usage is not None else db.query(ExtensionUsageCounter).filter(
        ExtensionUsageCounter.user_id == user.id,
        ExtensionUsageCounter.period_start == _period_start(),
    ).first()
    used = row.fresh_lookups if row else 0
    return {
        "tier": tier,
        "used": used,
        "limit": limit,
        "remaining": max(0, limit - used),
        "reset_at": _period_reset().isoformat() + "Z",
    }


def _snapshot_to_comps(snapshot: CompSnapshot) -> dict:
    stats = dict(snapshot.stats or {})
    stats["source"] = snapshot.source
    stats["samples"] = snapshot.sample_comps or []
    return stats


def _run_profit(buy_price: float, sell_price: float, prefs: AnalyzePreferences) -> dict:
    breakdown = calculate_profit(
        buy_price=Decimal(str(buy_price)),
        sell_price=Decimal(str(sell_price)),
        sell_platform=Platform(prefs.sell_platform),
        category=ProductCategory.GENERIC,
        outbound_shipping=Decimal(str(prefs.shipping_out)),
        tax_rate=Decimal(str(prefs.tax_rate)),
    )
    return {
        "buy_price": float(breakdown.buy_price),
        "sell_price": float(breakdown.sell_price),
        "platform_fee": float(breakdown.platform_fee),
        "fulfillment_fee": float(breakdown.fulfillment_fee),
        "shipping_in": float(breakdown.shipping_in),
        "shipping_out": float(breakdown.shipping_out),
        "tax": float(breakdown.tax),
        "return_risk_cost": float(breakdown.return_risk_cost),
        "total_costs": float(breakdown.total_costs),
        "net_profit": float(breakdown.net_profit),
        "roi": float(breakdown.roi),
        "margin": round(float(breakdown.net_profit) / float(breakdown.sell_price), 4) if breakdown.sell_price else 0.0,
        "break_even_sale_price": float(breakdown.total_costs),
        "is_profitable": breakdown.is_profitable,
    }


async def _fetch_and_store_snapshot(db: Session, query: str, condition: str = "unknown", consumer: str = "extension") -> CompSnapshot:
    """One fresh upstream lookup, filtered and cached (positive or negative).

    Rows are filtered/weighted toward the retail item's condition before the
    aggregate snapshot is computed. The condition is part of the cache identity
    because new and refurbished aggregates for the same query are not the same
    comp set.

    Every call passes the quota governor first — the upstream tier is finite
    and scans are not allowed to starve the humans.
    """
    from app.services.comp_service import check_comps_budget, record_comps_usage
    check_comps_budget(db, consumer)
    data = await fetch_compsapi(query)
    record_comps_usage(db, consumer, query)
    raw_items = data.get("items") or []
    items = filter_comp_items(raw_items)
    items, condition_meta = select_condition_items(items, condition)
    computed = compute_stats(items)
    stats = computed["stats"]
    stats.update(condition_meta)
    samples = pick_samples(computed["rows"])
    negative = (stats["sold_count"] or 0) == 0
    now = datetime.utcnow()
    qhash = query_hash(query) if condition in (None, "", "unknown", "mixed") else query_hash(f"{query} ::condition:{condition}")

    snapshot = db.query(CompSnapshot).filter(CompSnapshot.query_hash == qhash).first()
    if snapshot is None:
        snapshot = CompSnapshot(query_hash=qhash, query_text=query[:600], marketplace="ebay")
        db.add(snapshot)
    snapshot.source = "compsapi"
    snapshot.stats = stats
    snapshot.sample_comps = samples
    snapshot.negative = negative
    snapshot.fetched_at = now
    snapshot.expires_at = now + (NEGATIVE_TTL if negative else POSITIVE_TTL)
    db.flush()
    return snapshot


def _analysis_result_payload(
    analysis_input: dict,
    product: ExtractedProduct,
    product_key: str,
    snapshot: Optional[CompSnapshot],
    cache_state: str,
    cache_age_seconds: Optional[int],
    match: dict,
    profit: Optional[dict],
    score: dict,
    quota: dict,
    degraded: Optional[str] = None,
) -> dict:
    payload = {
        "product_key": product_key,
        "cache": {"state": cache_state, "age_seconds": cache_age_seconds},
        "match": match,
        "comps": _snapshot_to_comps(snapshot) if snapshot else None,
        "profit": profit,
        "deal_score": score,
        "quota": quota,
    }
    if degraded:
        payload["degraded"] = degraded
    return payload


async def _analyze_core(
    db: Session,
    user: User,
    body: AnalyzeRequest,
    correction_of: Optional[UUID] = None,
) -> dict:
    product = body.product
    prefs = body.preferences
    pkey = _product_key(product)
    now = datetime.utcnow()

    # 1. upsert product identity (user-independent, cache-shared)
    norm_title = normalize_title(product.title)
    prow = db.query(ExtensionProduct).filter(ExtensionProduct.product_key == pkey).first()
    if prow is None:
        prow = ExtensionProduct(
            product_key=pkey,
            retailer=product.retailer,
            retailer_item_id=product.retailerItemId,
            upc=product.upc,
            gtin=product.gtin,
            mpn=product.mpn,
            model=product.model,
            brand=product.brand,
            title=product.title[:600],
            normalized_title=norm_title[:600],
            category_hints=(product.categoryHints or [])[:20],
            extractor_versions=[product.extractorVersion],
        )
        db.add(prow)
    else:
        prow.last_seen_at = now
        versions = list(prow.extractor_versions or [])
        if product.extractorVersion not in versions:
            versions.append(product.extractorVersion)
            prow.extractor_versions = versions
    db.flush()

    # 2. comp query selection
    product_condition = normalize_condition(product.condition)
    custom = (prefs.custom_query or "").strip() or None
    if custom:
        query, method, base_conf = custom, "user_corrected", 0.7
    else:
        query, method, base_conf = build_comp_query({
            "brand": product.brand,
            "mpn": product.mpn,
            "model": product.model,
            "upc": product.upc or product.gtin,
            "title": product.title,
            "normalized_title": norm_title,
        })
        # Condition is passed through the comp pipeline as structured matching
        # state and cache identity. It is deliberately NOT glued onto the
        # primary keyword string: live validation showed "brand mpn refurbished"
        # over-constrains eBay title search to zero even when the correct item
        # has healthy secondary-market comps.
    qhash = query_hash(query) if product_condition in (None, "", "unknown", "mixed") else query_hash(f"{query} ::condition:{product_condition}")
    snapshot = db.query(CompSnapshot).filter(CompSnapshot.query_hash == qhash).first()
    fresh = snapshot is not None and snapshot.expires_at and snapshot.expires_at > now

    cache_state = "miss"
    degraded = None

    # 3. decide whether a fresh upstream lookup is needed (and affordable)
    force_cooled_down = False
    force_retry_after = 0
    if prefs.force_refresh and snapshot is not None and snapshot.fetched_at:
        snap_age = now - snapshot.fetched_at
        if snap_age < FORCE_REFRESH_MIN_INTERVAL:
            force_cooled_down = True
            force_retry_after = int((FORCE_REFRESH_MIN_INTERVAL - snap_age).total_seconds())
    needs_fetch = (prefs.force_refresh and not force_cooled_down) or not fresh
    usage = None
    if needs_fetch:
        usage = _usage_row(db, user)
        quota = _quota_payload(db, user, usage)
        if quota["remaining"] <= 0:
            if snapshot is not None:
                # quota exhausted but we can still serve what we have, labeled
                cache_state = "stale"
                degraded = "quota_exhausted"
            else:
                db.commit()
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "error": "quota_exhausted",
                        "message": "Monthly comp lookup quota reached — upgrade for more fresh lookups. Cached and saved analyses stay available.",
                        "quota": quota,
                    },
                )
        else:
            try:
                snapshot = await _fetch_and_store_snapshot(db, query, product_condition)
                usage.fresh_lookups = (usage.fresh_lookups or 0) + 1
                cache_state = "miss"
                # negative-result fallback: barcode-first queries are usually
                # empty on eBay even for hot products — retry once with the
                # next-best identity (counts as the same user-facing lookup;
                # upstream cost of one extra call is ~$0.001 and correctness
                # is the product).
                if snapshot.negative and not custom:
                    fallbacks = fallback_queries({
                        "brand": product.brand, "mpn": product.mpn, "model": product.model,
                        "upc": product.upc or product.gtin, "title": product.title,
                        "normalized_title": norm_title,
                    }, query)
                    if fallbacks:
                        alt = await _fetch_and_store_snapshot(db, fallbacks[0], product_condition)
                        if not alt.negative:
                            snapshot = alt
                            query = fallbacks[0]
                            # method honesty: falling back means the primary
                            # identity failed — cap confidence accordingly
                            base_conf = min(base_conf, 0.72)
                            method = method if method in ("mpn_exact", "model_strong") else "title_fuzzy"
            except CompProviderError as e:
                logger.warning("comps provider failure: %s", e)
                if snapshot is not None:
                    cache_state = "stale"
                    degraded = "provider_outage"
                else:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail={
                            "error": "provider_outage",
                            "message": "Sold-comp data provider is unavailable right now — try again shortly. No quota was consumed.",
                            "retryable": e.retryable,
                        },
                    )
    else:
        cache_state = "hit"

    cache_age = int((now - snapshot.fetched_at).total_seconds()) if snapshot and snapshot.fetched_at else None

    # 4. match bookkeeping + confidence
    stats = snapshot.stats or {}
    sold_count = stats.get("sold_count") or 0
    confidence = confidence_adjusted(base_conf, sold_count, stats.get("price_cv"))
    if snapshot.negative:
        confidence = min(confidence, 0.3)
    comp_condition_state = stats.get("comp_condition_state")
    if comp_condition_state == "sparse":
        confidence = min(confidence, 0.58)
    elif comp_condition_state == "mixed" and product_condition != "unknown":
        confidence = min(confidence, 0.5)
    match = {
        "confidence": confidence,
        "method": method,
        "query_used": query,
        "explanation": CONFIDENCE_REASONS.get(method, "matched by title text"),
    }

    link = ProductCompLink(
        product_key=pkey,
        comp_snapshot_id=snapshot.id,
        match_method=method,
        match_confidence=confidence,
        query_used=query[:600],
        corrected_by_user_id=user.id if custom else None,
    )
    db.add(link)

    # 5. profit math — existing service, never duplicated in JS
    profit = None
    buy = prefs.buy_price if prefs.buy_price is not None else product.price
    sell = prefs.sell_price if prefs.sell_price is not None else stats.get("median")
    if buy is not None and sell:
        profit = _run_profit(float(buy), float(sell), prefs)

    score = deal_score(profit or {"roi": 0, "net_profit": 0}, stats, confidence)

    # 6. persist + respond
    analysis_input = body.model_dump()
    analysis = ExtensionAnalysis(
        user_id=user.id,
        product_key=pkey,
        input=analysis_input,
        status="ready",
    )
    db.add(analysis)
    db.flush()

    quota = _quota_payload(db, user, usage)
    result = _analysis_result_payload(
        analysis_input, product, pkey, snapshot, cache_state, cache_age,
        match, profit, score, quota, degraded,
    )
    if force_cooled_down:
        result["cache"]["force_refresh_cooled_down"] = True
        result["cache"]["retry_after_seconds"] = force_retry_after
    result["analysis_id"] = str(analysis.id)
    result["status"] = "ready"
    analysis.result = result
    db.commit()
    return result




class ProductRequestBody(BaseModel):
    product: ExtractedProduct
    quantity: int = Field(1, ge=1, le=10000)  # bulk RFQ — how many units the buyer wants


@router.post("/product-request", status_code=status.HTTP_201_CREATED)
async def create_product_request(
    request: Request,
    body: ProductRequestBody,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    """Demand capture — "request this product" from the Lens panel.
    A request is someone telling us they'll buy BEFORE we spend anything;
    counts per normalized title are the tier-1 selection signal per spec.
    Idempotent per user+title (unique constraint) — repeated clicks are fine."""
    from app.db.models import ProductRequest
    from app.services.comp_service import normalize_title

    rate_limit_or_429("extension-product-request", f"u:{current_user.id}")
    norm = normalize_title(body.product.title)[:300]
    if len(norm) < 4:
        raise HTTPException(status_code=422, detail="Title too thin to identify a product")
    existing = db.query(ProductRequest).filter(
        ProductRequest.user_id == current_user.id,
        ProductRequest.normalized_title == norm,
    ).first()
    if existing:
        if body.quantity != existing.quantity_wanted:
            existing.quantity_wanted = body.quantity  # latest intent wins — the buyer refined their ask
            db.commit()
        return {"ok": True, "duplicate": True, "request_id": str(existing.id), "quantity": existing.quantity_wanted}
    row = ProductRequest(
        user_id=current_user.id,
        retailer=body.product.retailer,
        title=body.product.title[:300],
        normalized_title=norm,
        canonical_url=body.product.canonicalUrl,
        price_seen=body.product.price,
        retailer_item_id=(body.product.retailerItemId or None),
        quantity_wanted=body.quantity,
    )
    db.add(row)
    db.commit()
    # demand count for this product across all users — the number that matters
    count = db.query(ProductRequest).filter(ProductRequest.normalized_title == norm).count()
    return {"ok": True, "duplicate": False, "request_id": str(row.id), "demand_count": count}


@router.get("/product-requests/demand")
async def product_request_demand(
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
    limit: int = 25,
):
    """Ranked demand — most-requested products across all users. This feeds
    the selection pipeline ahead of trend terms (spec: requests outrank
    firehose signals because they ARE demand, not inference)."""
    from app.db.models import ProductRequest
    from sqlalchemy import func

    rows = (
        db.query(
            ProductRequest.normalized_title,
            func.count(ProductRequest.id).label("n"),
            func.max(ProductRequest.title).label("title"),
            func.avg(ProductRequest.price_seen).label("avg_price_seen"),
            func.sum(ProductRequest.quantity_wanted).label("units"),
        )
        .group_by(ProductRequest.normalized_title)
        .order_by(func.count(ProductRequest.id).desc())
        .limit(min(limit, 100))
        .all()
    )
    return {
        "demand": [
            {"title": r.title, "normalized": r.normalized_title, "requests": r.n,
             "units": int(r.units or r.n),  # bulk RFQ — units demanded across all requesters
             "avg_price_seen": float(r.avg_price_seen) if r.avg_price_seen else None}
            for r in rows
        ]
    }


@router.post("/analyze")
async def analyze(
    request: Request,
    body: AnalyzeRequest,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("extension-analyze", f"u:{current_user.id}")
    return await _analyze_core(db, current_user, body)


@router.get("/analyze/{analysis_id}")
async def get_analysis(
    analysis_id: UUID,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    row = db.query(ExtensionAnalysis).filter(
        ExtensionAnalysis.id == analysis_id,
        ExtensionAnalysis.user_id == current_user.id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    result = dict(row.result or {})
    result["analysis_id"] = str(row.id)
    result["status"] = row.status
    result["saved"] = row.saved
    result["created_at"] = row.created_at.isoformat() + "Z" if row.created_at else None
    return result


class CorrectQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=300)


@router.post("/analyze/{analysis_id}/correct-query")
async def correct_query(
    request: Request,
    analysis_id: UUID,
    body: CorrectQueryRequest,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    rate_limit_or_429("extension-correct", f"u:{current_user.id}")
    original = db.query(ExtensionAnalysis).filter(
        ExtensionAnalysis.id == analysis_id,
        ExtensionAnalysis.user_id == current_user.id,
    ).first()
    if original is None:
        raise HTTPException(status_code=404, detail="Analysis not found")

    usage = _usage_row(db, current_user)
    usage.corrections = (usage.corrections or 0) + 1

    try:
        rerun = AnalyzeRequest.model_validate(original.input)
    except Exception:
        raise HTTPException(status_code=422, detail="Original analysis input unavailable")
    rerun.preferences.custom_query = body.query
    result = await _analyze_core(db, current_user, rerun, correction_of=analysis_id)
    result["corrected_from"] = str(analysis_id)
    return result


@router.post("/analyze/{analysis_id}/save")
async def save_analysis(
    analysis_id: UUID,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    row = db.query(ExtensionAnalysis).filter(
        ExtensionAnalysis.id == analysis_id,
        ExtensionAnalysis.user_id == current_user.id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    row.saved = True
    db.commit()
    return {"success": True, "analysis_id": str(row.id), "saved": True}


@router.get("/history")
async def history(
    limit: int = 50,
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 200))
    rows = db.query(ExtensionAnalysis).filter(
        ExtensionAnalysis.user_id == current_user.id,
    ).order_by(ExtensionAnalysis.created_at.desc()).limit(limit).all()
    out = []
    for r in rows:
        res = r.result or {}
        inp = r.input or {}
        prod = (inp.get("product") or {})
        out.append({
            "analysis_id": str(r.id),
            "product_key": r.product_key,
            "retailer": prod.get("retailer"),
            "title": prod.get("title"),
            "canonicalUrl": prod.get("canonicalUrl"),
            "price": prod.get("price"),
            "score": (res.get("deal_score") or {}).get("score"),
            "net_profit": (res.get("profit") or {}).get("net_profit") if res.get("profit") else None,
            "median_sold": (res.get("comps") or {}).get("median") if res.get("comps") else None,
            "saved": r.saved,
            "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
        })
    return out


@router.get("/quota")
async def quota(
    current_user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    return _quota_payload(db, current_user)
