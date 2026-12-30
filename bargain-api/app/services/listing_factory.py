"""CJ product → TikTok-ready listing package, with multipack economics built in.

Strategy encoded from verified numbers (2026-12-29):
- $29.99 is the magic ceiling: under $30 the buyer pays the $5.99 shipping,
  over $30 free-shipping expectation makes the seller eat freight
- multipacks amortize freight (measured slope: q1=$6.03 q2=$7.22 q3=$8.32
  on a 115g item — per-unit freight drops 54% at qty 3)
- own-content sales (0% creator commission) are worth +$4-5/order — every
  listing package computes both so the pricing decision is explicit

Everything the TikTok listing needs, generated from one CJ pid:
title, description, images, variant ladder with per-shape margins.
No TikTok API dependency — output is a portable dict ready for whatever
sync mechanism lands after seller verification.
"""
import logging
import re

import httpx

from app.services.selection_pipeline import (
    CJ_BASE,
    TIKTOK_BUYER_SHIPPING,
    FREE_SHIP_THRESHOLD,
    TIKTOK_REFERRAL,
    CREATOR_COMMISSION,
    STRIPE_PCT,
    STRIPE_FIXED,
    RETURN_RESERVE,
    cj_product_detail,
    pick_variant,
    cj_freight_us,
)

logger = logging.getLogger(__name__)

MAGIC_PRICE = 29.99  # highest price where the buyer still pays shipping


def margin(price: float, qty: int, unit_cost: float, freight_total: float, creator: bool = True) -> float:
    buyer_ship = TIKTOK_BUYER_SHIPPING if price < FREE_SHIP_THRESHOLD else 0.0
    collected = price + buyer_ship
    cc = CREATOR_COMMISSION if creator else 0.0
    fees = collected * (TIKTOK_REFERRAL + cc + STRIPE_PCT + RETURN_RESERVE) + STRIPE_FIXED
    return round(collected - qty * unit_cost - freight_total - fees, 2)


def clean_title(raw: str, max_len: int = 34 + 66) -> str:
    """CJ titles are keyword-stuffed SEO strings. TikTok titles should read like
    a human wrote them: lead with the product identity, drop the filler."""
    t = re.sub(r"\s+", " ", raw or "").strip()
    drop = {"hot", "new", "sale", "wholesale", "dropshipping", "2024", "2025", "2026", "factory", "oem"}
    words = [w for w in t.split() if w.lower() not in drop]
    return " ".join(words)[:max_len].strip()


def freight_for_qty(vid, qty: int, token: str) -> float:
    """Real CJ freight for qty units of one variant in a single parcel."""
    try:
        r = httpx.post(
            f"{CJ_BASE}/logistic/freightCalculate",
            json={"startCountryCode": "US", "endCountryCode": "US",
                  "products": [{"vid": str(vid), "quantity": qty}]},
            headers={"CJ-Access-Token": token},
            timeout=20.0,
        )
        chans = [c for c in (r.json().get("data") or []) if c.get("logisticPrice")]
        return float(min(chans, key=lambda c: c["logisticPrice"])["logisticPrice"]) if chans else 0.0
    except Exception as e:
        logger.warning("freight qty=%s failed: %s", qty, e)
        return 0.0


def price_ladder(unit_cost: float, freights: dict, comps_median: float | None) -> list[dict]:
    """The multipack ladder: single / 2-pack / 3-pack with honest margins for
    creator vs own-content channels. Pricing logic:
    - single anchors near comps median (never above market)
    - packs price under MAGIC_PRICE where possible (buyer-pays-shipping zone)
    - every rung reports both margins so the tradeoff is explicit
    """
    rungs = []
    base_single = round((comps_median or 24.99) * 0.92 - 0.01, 2) if comps_median else 24.99
    shapes = [
        (1, base_single),
        (2, min(round(base_single * 2 * 0.72, 2) - 0.01, MAGIC_PRICE)),   # ~28% multipack discount, capped at magic price
        (3, round(base_single * 3 * 0.68, 2) - 0.01),                      # deeper discount, over threshold is fine here
    ]
    for qty, price in shapes:
        fq = freights.get(qty, 0.0)
        rungs.append({
            "qty": qty,
            "price": round(price, 2),
            "freight": fq,
            "net_creator": margin(price, qty, unit_cost, fq, creator=True),
            "net_own_content": margin(price, qty, unit_cost, fq, creator=False),
            "buyer_pays_shipping": price < FREE_SHIP_THRESHOLD,
        })
    return rungs


def build_listing(pid: str, cj_token: str, comps_median: float | None = None) -> dict | None:
    """One CJ pid → complete listing package. comps_median injected (quota lives
    outside); when absent, single-unit pricing uses the default anchor."""
    detail = cj_product_detail(pid, cj_token)
    if not detail:
        return None
    v = pick_variant(detail)
    if not v:
        return None
    unit_cost = float(v.get("variantSellPrice") or 0)
    freights = {q: freight_for_qty(v.get("vid"), q, cj_token) for q in (1, 2, 3)}

    images = []
    if detail.get("bigImage"):
        images.append(detail["bigImage"])
    for vv in (detail.get("variants") or [])[:6]:
        if vv.get("variantImage") and vv["variantImage"] not in images:
            images.append(vv["variantImage"])

    title = clean_title(detail.get("productNameEn") or detail.get("nameEn") or "")
    ladder = price_ladder(unit_cost, freights, comps_median)
    best = max(ladder, key=lambda r: r["net_own_content"])

    return {
        "pid": pid,
        "title": title,
        "variant_key": v.get("variantKey"),
        "vid": v.get("vid"),
        "unit_cost": unit_cost,
        "weight_g": v.get("variantWeight"),
        "images": images[:9],
        "ladder": ladder,
        "recommended_shape": f"{best['qty']}-pack @ ${best['price']} — net ${best['net_own_content']} own-content / ${best['net_creator']} creator",
        "aging_days": None,  # freight channel aging — populated when order routing lands
        "notes": "US-warehouse only. Verify TikTok category before sync. Images hotlink CJ CDN — rehost before listing if TikTok requires it.",
    }
