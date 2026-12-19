"""Sold-comp sourcing + caching for the BargainHuntrs Lens extension.

Primary vendor: CompsAPI (validated in .devin/drafts/comps-data-validation.md —
the only tested vendor whose Best-Offer rows report true accepted prices,
median 10.7% below ask; the other vendors systematically overstate comps).
Self-scraping eBay is dead (Akamai wall, verified) and is not a fallback here.

Design rules inherited from the spec:
- cache-first: comp snapshots are user-independent and shared across hunters
- negative caching so repeated junk misses don't burn upstream quota
- never fabricate confidence — low sample / fuzzy match says so plainly
"""
import hashlib
import re
import statistics
from datetime import datetime, timedelta
from typing import Optional

import httpx

from app.core.config import settings

# Titles matching these are accessories/parts noise, not the product itself.
# Applied both as eBay minus-words in the query and as a client-side filter.
JUNK_MINUS_WORDS = "-case -cover -skin -sleeve -parts -part -repair -replacement -cord -charger -manual -broken"  # appended to upstream queries; deliberately conservative (no -for: too many legit titles use it)
JUNK_TITLE_RE = re.compile(
    r"\b(for parts|not working|broken|empty box|manual only|replacement part|"
    r"as-is|as is|repair|case only|cover only|skin|sleeve|screen protector|"
    r"charging cable|power cord|ac adapter|carrying case|fits |compatible with)\b",
    re.IGNORECASE,
)

# Retailer noise stripped from titles before building comp queries.
TITLE_NOISE_RE = re.compile(
    r"\b(walmart\.com|target|best buy|bestbuy|free shipping|new|sale|clearance|"
    r"rollback|online only|in stores only|limited time|hot buy)\b",
    re.IGNORECASE,
)


def normalize_title(title: str) -> str:
    t = TITLE_NOISE_RE.sub(" ", title or "")
    t = re.sub(r"[^\w\s\-/]", " ", t)
    t = re.sub(r"\s+", " ", t).strip().lower()
    return t


def query_hash(query: str, marketplace: str = "ebay") -> str:
    norm = re.sub(r"\s+", " ", query.strip().lower())
    return hashlib.sha256(f"{marketplace}:{norm}".encode("utf-8")).hexdigest()


def _strongest_tokens(normalized: str, max_tokens: int = 8) -> str:
    """Keep tokens that carry product identity: model-ish alphanumerics first,
    then the leading noun phrase. Stopwords and size words go."""
    stop = {"the", "a", "an", "and", "or", "of", "with", "in", "for", "on", "by", "ct", "pack", "count", "pk"}
    tokens = [t for t in normalized.split() if t not in stop]
    modelish = [t for t in tokens if re.search(r"[a-z]", t) and re.search(r"\d", t)]
    plain = [t for t in tokens if t not in modelish]
    ordered = modelish + plain
    return " ".join(ordered[:max_tokens])


def build_comp_query(product: dict) -> tuple[str, str, float]:
    """Choose the comp query + match method + base confidence.

    Returns (query, method, base_confidence). Confidence follows the spec:
    UPC exact 0.9+; MPN/model exact 0.75–0.9; strong title w/ brand 0.55–0.75;
    title-only fuzzy <0.55.
    """
    brand = (product.get("brand") or "").strip()
    mpn = (product.get("mpn") or "").strip()
    model = (product.get("model") or "").strip()
    upc = (product.get("upc") or product.get("gtin") or "").strip()
    norm = product.get("normalized_title") or normalize_title(product.get("title") or "")

    ident = mpn or model

    # Reality check (validated live 2026-12-29): CompsAPI searches eBay titles,
    # and sellers almost never put barcodes in titles — UPC-first queries come
    # back empty even for hot products. Brand+MPN/model is the strongest
    # *productive* query; UPC is kept as a fallback path, not the primary.
    if brand and ident:
        return (f"{brand} {ident}", "mpn_exact", 0.82)

    if ident:
        return (ident, "model_strong", 0.72)

    if upc and len(upc) >= 8:
        parts = [upc]
        if model:
            parts.append(model)
        elif mpn:
            parts.append(mpn)
        return (" ".join(parts), "upc_exact", 0.90)

    if brand:
        core = _strongest_tokens(norm, max_tokens=5)
        # avoid doubling the brand inside the token string
        core = re.sub(re.escape(brand.lower()), "", core).strip()
        core = re.sub(r"\s+", " ", core)
        if core:
            return (f"{brand} {core}", "title_fuzzy", 0.62)
        return (brand, "title_fuzzy", 0.56)

    core = _strongest_tokens(norm)
    return (core, "title_fuzzy", 0.45)


ACCESSORY_NOUN_RE = re.compile(
    r"\b(beater|dough hook|whisk|knob|gasket|o-ring|power cord|charging cable|"
    r"cable|charger|adapter|case|cover|skin|sleeve|screen protector|protector|"
    r"replacement|spare part|strap|mount|bracket|holder|stand|filter|battery|"
    r"remote control|manual|lid only|cap only)\b",
    re.IGNORECASE,
)


def fallback_queries(product: dict, primary_query: str) -> list[str]:
    """Ordered alternate queries when the primary comes back negative.

    UPC ↔ MPN/title cross-fallbacks: barcode queries are exact but usually
    empty on eBay; title queries always hit *something* but weaker. Each
    fallback costs upstream money, so callers use at most one.
    """
    brand = (product.get("brand") or "").strip()
    mpn = (product.get("mpn") or "").strip()
    model = (product.get("model") or "").strip()
    upc = (product.get("upc") or product.get("gtin") or "").strip()
    norm = product.get("normalized_title") or normalize_title(product.get("title") or "")
    ident = mpn or model

    out: list[str] = []
    if upc and len(upc) >= 8 and upc not in primary_query:
        out.append(upc)
    if brand and ident and f"{brand} {ident}" != primary_query:
        out.append(f"{brand} {ident}")
    elif ident and ident != primary_query and ident not in primary_query:
        out.append(ident)
    core = _strongest_tokens(norm, max_tokens=6)
    if core and core != primary_query:
        out.append((f"{brand} {core}".strip() if brand else core))
    # dedupe preserving order, drop the primary itself
    seen = {primary_query.strip().lower()}
    uniq = []
    for q in out:
        k = q.strip().lower()
        if k and k not in seen:
            seen.add(k)
            uniq.append(q)
    return uniq


def filter_comp_items(items: list[dict], query: str = "") -> list[dict]:
    """Drop junk/accessory rows and non-positive prices.

    Accessory-noun filtering is query-aware: when the user is actually
    sourcing a case/cable/charger product, those words can't be junk markers,
    so any accessory term present in the query itself is disarmed for that
    lookup. Wrong-item rows still get caught by price outlier trimming.
    """
    qwords = set(re.sub(r"[^\w\s]", " ", (query or "").lower()).split())
    out = []
    for it in items or []:
        try:
            price = float(it.get("price") or 0)
        except (TypeError, ValueError):
            continue
        if price <= 0:
            continue
        title = it.get("title") or ""
        if JUNK_TITLE_RE.search(title):
            continue
        m = ACCESSORY_NOUN_RE.search(title)
        if m and m.group(1).lower() not in qwords:
            # "stand" and "holder" are too ambiguous to drop on their own
            if m.group(1).lower() not in ("stand", "holder", "mount", "filter", "battery"):
                continue
        # accessory-for-product pattern: "Beater for KitchenAid...", generic "for X" accessories
        if re.match(r"^\w+ for ", title, re.IGNORECASE) and ACCESSORY_NOUN_RE.search(title):
            continue
        out.append(it)

    # currency purity: mixed-marketplace rows (EU/UK converted to odd USD
    # amounts) inflate variance. CompsAPI flags us_sale per row — when enough
    # US rows exist, drop the rest; sparse long-tail keeps everything rather
    # than starving the stats.
    us_rows = [it for it in out if it.get("us_sale") is True]
    if len(us_rows) >= 3:
        return us_rows
    return out


def remove_price_outliers(prices: list[float]) -> list[float]:
    """IQR outlier trim — accessory rows that survive title filtering usually
    sit far below the real product price band."""
    if len(prices) < 4:
        return prices
    s = sorted(prices)
    q1 = statistics.quantiles(s, n=4)[0]
    q3 = statistics.quantiles(s, n=4)[2]
    iqr = q3 - q1
    if iqr <= 0:
        return prices
    lo = q1 - 1.5 * iqr
    hi = q3 + 1.5 * iqr
    kept = [p for p in prices if lo <= p <= hi]
    return kept or prices


def compute_stats(items: list[dict], lookback_days: int = 90) -> dict:
    now = datetime.utcnow()
    rows = []
    for it in items:
        price = float(it["price"])
        sold_at = None
        raw = it.get("last_sold") or it.get("ended_at")
        if raw:
            try:
                sold_at = datetime.fromisoformat(str(raw).replace("Z", "+00:00")).replace(tzinfo=None)
            except (ValueError, TypeError):
                sold_at = None
        rows.append({"price": price, "sold_at": sold_at, "raw": it})

    prices = [r["price"] for r in rows]
    kept_prices = remove_price_outliers(prices)
    kept_set = sorted(kept_prices)
    # keep rows whose price survived the trim
    trimmed = [r for r in rows if r["price"] in set(kept_prices)]

    cutoff30 = now - timedelta(days=30)
    sold30 = sum(1 for r in trimmed if r["sold_at"] and r["sold_at"] >= cutoff30)
    latest = max((r["sold_at"] for r in trimmed if r["sold_at"]), default=None)

    n = len(trimmed)
    stats = {
        "lookback_days": lookback_days,
        "sold_count": n,
        "sold_count_raw": len(rows),
        "sold_count_30d": sold30,
        "sales_per_day_30d": round(sold30 / 30.0, 3),
        # true sell-through needs an active-supply denominator we don't have —
        # this stays null rather than pretending (spec: velocity proxy only)
        "sell_through_estimate": None,
        "median": round(statistics.median(kept_set), 2) if kept_set else None,
        "p25": round(statistics.quantiles(kept_set, n=4)[0], 2) if len(kept_set) >= 4 else (min(kept_set) if kept_set else None),
        "p75": round(statistics.quantiles(kept_set, n=4)[2], 2) if len(kept_set) >= 4 else (max(kept_set) if kept_set else None),
        "min": round(min(kept_set), 2) if kept_set else None,
        "max": round(max(kept_set), 2) if kept_set else None,
        "latest_sold_at": latest.isoformat() + "Z" if latest else None,
        # variance signal for the deal score: coefficient of variation
        "price_cv": round(statistics.pstdev(kept_set) / statistics.mean(kept_set), 3) if len(kept_set) >= 2 and statistics.mean(kept_set) else None,
    }
    return {"stats": stats, "rows": trimmed}


def pick_samples(rows: list[dict], limit: int = 5) -> list[dict]:
    """Representative samples for the panel — newest first, normalized facts
    only, outbound links structured so EPN rover tracking can wrap later."""
    def key(r):
        return r["sold_at"] or datetime.min
    out = []
    for r in sorted(rows, key=key, reverse=True)[:limit]:
        it = r["raw"]
        out.append({
            "item_id": str(it.get("item_id") or ""),
            "title": (it.get("title") or "")[:200],
            "price": round(float(it["price"]), 2),
            "sold_at": r["sold_at"].isoformat() + "Z" if r["sold_at"] else None,
            "condition": it.get("condition"),
            "url": it.get("url") or (f"https://www.ebay.com/itm/{it.get('item_id')}" if it.get("item_id") else None),
            "image": it.get("image"),
            "best_offer": it.get("best_offer"),
        })
    return out


class CompProviderError(Exception):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


async def fetch_compsapi(query: str, days: int = 90) -> dict:
    """One upstream CompsAPI comp search. Raises CompProviderError on failure;
    callers decide degraded-vs-error and negative caching."""
    if not settings.COMPSAPI_KEY:
        raise CompProviderError("comps provider not configured", retryable=False)
    params = {
        "q": query,
        "days": days,
        "size": 240,
        "best_offer": 1,
    }
    if JUNK_MINUS_WORDS not in params["q"]:
        params["q"] = f'{params["q"]} {JUNK_MINUS_WORDS}'
    headers = {"X-API-Key": settings.COMPSAPI_KEY, "User-Agent": "bargainhuntrs-lens/0.1"}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(f"{settings.COMPSAPI_BASE_URL}/v1/comps", params=params, headers=headers)
    except httpx.HTTPError as e:
        raise CompProviderError(f"comps provider unreachable: {type(e).__name__}") from e
    if resp.status_code == 429:
        raise CompProviderError("comps provider rate limited", retryable=True)
    if resp.status_code in (401, 403):
        raise CompProviderError("comps provider auth failed", retryable=False)
    if resp.status_code >= 500:
        raise CompProviderError("comps provider error", retryable=True)
    if resp.status_code != 200:
        raise CompProviderError(f"comps provider HTTP {resp.status_code}", retryable=False)
    try:
        return resp.json()
    except ValueError as e:
        raise CompProviderError("comps provider returned malformed JSON") from e


def confidence_adjusted(base: float, sold_count: int, price_cv: Optional[float]) -> float:
    """Low sample count or high variance lowers confidence — honesty over theater."""
    c = base
    if sold_count < 3:
        c = min(c, 0.4)
    elif sold_count < 6:
        c = min(c, c - 0.08)
    if price_cv is not None and price_cv > 0.5:
        c = min(c, c - 0.1)
    return round(max(0.0, min(1.0, c)), 2)


CONFIDENCE_REASONS = {
    "upc_exact": "matched by product barcode (UPC/GTIN)",
    "mpn_exact": "matched by brand + model/part number",
    "model_strong": "matched by model number",
    "title_fuzzy": "matched by product title text only — verify these comps are the same item",
    "user_corrected": "query corrected by you",
}


def deal_score(profit: dict, stats: dict, confidence: float) -> dict:
    """Transparent 0–100 score per spec: 35% profit/ROI, 25% demand velocity,
    20% match confidence, 10% comp sample quality, 10% price stability.
    Hard caps: <0.55 confidence → 49; <3 sold comps → 59; 0 comps → no score.
    """
    sold = stats.get("sold_count") or 0
    if sold == 0 or stats.get("median") is None:
        return {"score": None, "cap_reason": "insufficient_data", "factors": None}

    roi = profit.get("roi") or 0.0
    net = profit.get("net_profit") or 0.0
    # profit strength: ROI 0% → 0, 50%+ → full; negative floored at 0
    profit_strength = max(0.0, min(1.0, roi / 0.5))
    if net <= 0:
        profit_strength = 0.0

    # demand: 0.5+ sales/day is strong for a flip item
    vel = stats.get("sales_per_day_30d") or 0.0
    demand_strength = max(0.0, min(1.0, vel / 0.5))

    sample_strength = max(0.0, min(1.0, sold / 20.0))

    cv = stats.get("price_cv")
    stability = 1.0 if cv is None else max(0.0, min(1.0, 1.0 - (cv / 0.6)))

    factors = {
        "profit_roi": round(profit_strength, 2),
        "demand_velocity": round(demand_strength, 2),
        "match_confidence": round(confidence, 2),
        "comp_sample_quality": round(sample_strength, 2),
        "price_stability": round(stability, 2),
    }
    raw = (
        35 * profit_strength
        + 25 * demand_strength
        + 20 * confidence
        + 10 * sample_strength
        + 10 * stability
    )
    score = int(round(raw))
    cap_reason = None
    if confidence < 0.55 and score > 49:
        score = 49
        cap_reason = "low_match_confidence"
    if sold < 3 and score > 59:
        score = 59
        cap_reason = "small_sample"
    return {"score": score, "cap_reason": cap_reason, "factors": factors}
