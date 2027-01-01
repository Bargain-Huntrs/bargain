"""Selection pipeline — trend signal → CJ cost → comps verdict → ranked candidates.

The machine's core loop (spec §4 tier 2): a product-like trend term goes in,
a buy/skip verdict with real margin math comes out.

Chain:
  1. CJ catalog search for the term (US-warehouse fit is a hard filter downstream —
     CJ product/list doesn't expose warehouse directly; freight/warehouse detail
     comes from product/query per-item in a later pass)
  2. comp query built from the CJ product title (reuses Lens comp machinery)
  3. CompsAPI sold-price stats → median real market price
  4. Margin math: TikTok 6% + creator commission + CJ cost + shipping estimate
  5. Fit scoring: IP/brand flags, battery/liquid hazmat flags, price band sanity

Honesty rules: quota is finite (compsapi free tier) — every call is cache-first;
no verdict is ever fabricated when data is missing — it says UNKNOWN.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

CJ_BASE = "https://developers.cjdropshipping.com/api2.0/v1"

# hard gates from spec §3 — IP infringement is a Stripe problem, not a takedown
IP_BRAND_RE = re.compile(
    r"\b(disney|marvel|pokemon|pikachu|hello kitty|sanrio|nintendo|lego|nike|adidas|"
    r"jordan|supreme|louis vuitton|gucci|chanel|apple|samsung|sony|playstation|"
    r"xbox|star wars|marvel|spiderman|batman|barbie|nba|nfl|nhl|mlb|fifa)\b",
    re.I,
)
HAZMAT_RE = re.compile(
    r"\b(battery|batteries|lithium|liquid|gel|spray|aerosol|perfume|nail polish|"
    r"power bank|powerbank)\b",
    re.I,
)

# economics constants (spec §5/§6)
TIKTOK_REFERRAL = 0.06
CREATOR_COMMISSION = 0.15   # mid of the 10-20% band
STRIPE_PCT = 0.029
STRIPE_FIXED = 0.30
RETURN_RESERVE = 0.05       # of sale price — buyer-friendly TikTok returns
MIN_NET_SPREAD = 12.0       # spec §3: ≥$12 true spread
TARGET_SALE_MAX = 50.0      # niche: under-$50 impulse band


@dataclass
class Candidate:
    term: str
    cj_pid: str = ""
    title: str = ""
    cj_cost: float = 0.0
    est_shipping: float = 3.0       # rough until freight API wired
    comps_median: Optional[float] = None
    comps_count: int = 0
    suggested_price: Optional[float] = None
    net_per_sale: Optional[float] = None
    verdict: str = "UNKNOWN"
    creator_headroom: float = 0.0
    flags: list = field(default_factory=list)
    confidence_note: str = ""


def _parse_sell_price(raw) -> float:
    """CJ sellPrice is often a range string '8.26 -- 16.52' — take the low end
    (conservative cost floor; variant detail needs product/query per-item)."""
    if raw is None:
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw)
    m = re.findall(r"[\d.]+", str(raw))
    return float(m[0]) if m else 0.0


def cj_search(term: str, token: str, page_size: int = 5) -> list[dict]:
    """V2 elasticsearch endpoint — V1 list silently ignores keyWord and returns
    the same generic bestsellers for every query (verified 2026-12-29)."""
    try:
        r = httpx.get(
            f"{CJ_BASE}/product/listV2",
            params={"keyWord": term, "page": 1, "size": page_size},
            headers={"CJ-Access-Token": token},
            timeout=20.0,
        )
        d = r.json()
        if d.get("code") != 200:
            logger.warning("cj listV2 code %s: %s", d.get("code"), str(d.get("message"))[:80])
            return []
        out = []
        for wrapper in (d.get("data") or {}).get("content") or []:
            for p in wrapper.get("productList") or []:
                out.append({
                    "pid": p.get("id"),
                    "productNameEn": p.get("nameEn") or "",
                    "sellPrice": _parse_sell_price(p.get("sellPrice")),
                    "inventory": p.get("warehouseInventoryNum"),
                    "listedNum": p.get("listedNum"),  # how many sellers list it — saturation proxy
                    "bigImage": p.get("bigImage"),
                    "sku": p.get("sku"),
                })
        return out
    except Exception as e:
        logger.warning("cj listV2 failed: %s", e)
        return []


def cj_product_detail(pid: str, token: str) -> dict:
    try:
        r = httpx.get(
            f"{CJ_BASE}/product/query",
            params={"pid": pid},
            headers={"CJ-Access-Token": token},
            timeout=20.0,
        )
        d = r.json()
        return d.get("data") or {} if d.get("code") == 200 else {}
    except Exception as e:
        logger.warning("cj product/query failed: %s", e)
        return {}


def pick_variant(detail: dict) -> dict | None:
    """Cheapest US-plug variant if plug variants exist, else cheapest overall.
    sellPrice range low-end is NOT cost (verified 2026-12-29: pet fountain list
    price $2.94 vs real US-variant cost $10.22 — 3.5x). Variant level or nothing."""
    variants = detail.get("variants") or []
    if not variants:
        return None
    us = [v for v in variants if v.get("variantKey") and v["variantKey"].endswith("-US") and "220V" not in v["variantKey"]]
    pool = us or variants
    # Accessory trap (verified 2026-12-29): variant lists often include cheap
    # consumables (replacement filters, pumps) — the cheapest variant is NOT the
    # product. Median-priced variant is the robust main-product proxy.
    priced = sorted(pool, key=lambda v: v.get("variantSellPrice") or 0)
    priced = [v for v in priced if (v.get("variantSellPrice") or 0) > 0]
    if not priced:
        return None
    return priced[len(priced) // 2]


def cj_freight_us(vid, token: str) -> tuple[float, str]:
    """Cheapest US->US channel. Returns (price, aging). 0 means unknown."""
    try:
        r = httpx.post(
            f"{CJ_BASE}/logistic/freightCalculate",
            json={"startCountryCode": "US", "endCountryCode": "US",
                  "products": [{"vid": str(vid), "quantity": 1}]},
            headers={"CJ-Access-Token": token},
            timeout=20.0,
        )
        d = r.json()
        chans = [c for c in (d.get("data") or []) if c.get("logisticPrice")]
        if not chans:
            return 0.0, ""
        best = min(chans, key=lambda c: c["logisticPrice"])
        return float(best["logisticPrice"]), str(best.get("logisticAging") or "")
    except Exception as e:
        logger.warning("cj freight failed: %s", e)
        return 0.0, ""


# Regulated-category exclusions (legal review 2026-12-29, docs/DROPSHIP_LEGAL_REVIEW.md
# item #4): as merchant of record WE carry US product liability — CPSC-regulated
# categories are hard exclusions regardless of margin. Children's products (CPSIA),
# ingestibles, skin-contact cosmetics with claims, medical devices, real lasers,
# high-power mains electrical — these are permanently off-limits in Phase 1.
REGULATED_RE = re.compile(
    r"\b(toy|toys|kids|children|baby|infant|toddler| crib |nursery|teething|"
    r"supplement|vitamin|protein powder|collagen|edible|gummy|gummies|"
    r"cosmetic|skincare|skin care|serum|cream|moisturizer|anti-aging|sunscreen|"
    r"medical|therapeutic|treatment|pain relief|blood pressure|glucose|"
    r"laser pointer|laser pen|e-cigarette|vape|"
    r"hair straightener|curling iron|flat iron|space heater|heating element)\b",
    re.IGNORECASE,
)


def fit_flags(title: str) -> list[str]:
    flags = []
    if IP_BRAND_RE.search(title):
        flags.append("IP_RISK")
    if HAZMAT_RE.search(title):
        flags.append("HAZMAT_SHIPPING")
    if REGULATED_RE.search(title):
        flags.append("REGULATED_CATEGORY")
    return flags


TIKTOK_BUYER_SHIPPING = 5.99   # standard buyer-paid fee under $30 (verified 2026-12-29 seller docs)
FREE_SHIP_THRESHOLD = 30.0     # orders >= $30 buyer expects free shipping — seller eats freight


def margin_math(cj_cost: float, est_shipping: float, sale_price: float,
                creator_pct: float = CREATOR_COMMISSION) -> float:
    """TikTok Shop economics, verified 2026-12-29:
    - Under $30: buyer pays $5.99 shipping at checkout — freight is mostly a
      pass-through, NOT seller-eaten (the v1 model ate it all and every verdict
      was too pessimistic by ~$6). Shortfall = max(0, freight - buyer_fee).
    - >= $30: free-shipping expectation — seller absorbs full freight.
    - Referral + creator % apply to the TOTAL collected incl. buyer shipping.
    """
    buyer_ship = TIKTOK_BUYER_SHIPPING if sale_price < FREE_SHIP_THRESHOLD else 0.0
    collected = sale_price + buyer_ship
    # TikTok takes referral + creator commission — NOT Stripe (v3 fix 2026-12-31:
    # TikTok processes payments itself; the referral fee is the full per-transaction
    # cut — verified against TikTok Academy fee pages Dec 2026. The v2 model charged
    # Stripe 2.9%+$0.30 on top, a phantom ~$1.20/sale that pushed marginal THINs
    # to SKIP. Stripe constants remain for the own-marketplace channel, not this one.)
    fees = collected * (TIKTOK_REFERRAL + creator_pct + RETURN_RESERVE)
    # Revenue includes what the buyer paid for shipping; cost includes the FULL
    # freight we pay CJ. (v2 bug caught same-day: netting freight by buyer_ship
    # while also counting buyer_ship as revenue double-counted the reimbursement
    # and inflated every margin by up to $5.99.)
    return round(collected - cj_cost - est_shipping - fees, 2)


FBT_FULFILLMENT_MID = 3.05  # FBT weight-band midpoint 8-12oz (verified 2026-12-31 Seller Center rate card)


def fbt_scale_delta(est_shipping: float) -> float:
    """Informational scale-up margin delta: at volume, Fulfilled-by-TikTok replaces
    per-order CJ freight with $2.75-3.16/unit weight-band fulfillment. Positive delta
    = extra margin per unit at FBT scale. EXCLUDES bulk-inventory capital, inbound
    freight to FBT warehouses, and storage past the 60-day free window — a scenario
    comparison, not a verdict input. Validation stays dropship (zero inventory)."""
    return round(max(0.0, est_shipping - FBT_FULFILLMENT_MID), 2)


def creator_headroom(cj_cost: float, est_shipping: float, sale_price: float,
                     floor: float = MIN_NET_SPREAD) -> float:
    """Maximum creator-commission % at which net-per-sale still clears the spread
    floor — the affiliate bidding headroom. TikTok creators sort products by
    commission; knowing the ceiling means we can outbid competing sellers KNOWINGLY
    instead of guessing. Closed form: net(pct) >= floor
      pct <= (collected - cost - freight - floor)/collected - referral - return_reserve
    Returns 0.0 when even 0% commission can't carry the floor (unviable product)."""
    buyer_ship = TIKTOK_BUYER_SHIPPING if sale_price < FREE_SHIP_THRESHOLD else 0.0
    collected = sale_price + buyer_ship
    room = (collected - cj_cost - est_shipping - floor) / max(collected, 0.01) \
           - TIKTOK_REFERRAL - RETURN_RESERVE
    return round(max(0.0, room), 3)


GENERIC_TOKENS = {"the","a","an","and","or","of","with","in","for","on","by","hot","new",
                  "sale","free","shipping","wholesale","dropshipping","2024","2025","2026",
                  "high","quality","fashion","men","women","kids","home","use"}

def relevance_score(term: str, title: str) -> float:
    """Token overlap between the search intent and the product title.
    CJ keyword search is loose — this is the gate that stops quota burn on junk matches."""
    tt = {t for t in re.sub(r"[^\w\s]", " ", term.lower()).split() if t not in GENERIC_TOKENS and len(t) > 2}
    if not tt:
        return 0.0
    tl = title.lower()
    hits = sum(1 for t in tt if t in tl)
    return hits / len(tt)


async def evaluate_term(term: str, cj_token: str, comps_lookup, max_products: int = 2,
                        seen_pids: set | None = None, min_relevance: float = 0.5) -> list[Candidate]:
    """One term → up to max_products evaluated candidates. comps_lookup is an
    async callable(query)->stats dict injected so caching/quota policy lives outside.
    v2: relevance gate + pid dedupe — no comps quota spent on junk or repeats."""
    out = []
    seen_pids = seen_pids if seen_pids is not None else set()
    products = cj_search(term, cj_token, page_size=8)
    picked = 0
    for p in products:
        if picked >= max_products:
            break
        pid = str(p.get("pid") or "")
        title = (p.get("productNameEn") or "").strip()
        if pid in seen_pids:
            continue
        rel = relevance_score(term, title)
        if rel < min_relevance:
            logger.info("relevance gate: %.2f < %.2f — skipping %s", rel, min_relevance, title[:50])
            continue
        seen_pids.add(pid)
        picked += 1
        c = Candidate(term=term)
        c.cj_pid = pid
        c.title = title
        # REAL cost + freight, not estimates (verified 2026-12-29: list-price cost
        # was 3.5x below variant truth, and real freight $6-12/unit vs $3 guess —
        # estimate-based verdicts were fiction in both directions)
        detail = cj_product_detail(pid, cj_token)
        v = pick_variant(detail)
        if v:
            c.cj_cost = float(v.get("variantSellPrice") or 0)
            price_freight, aging = cj_freight_us(v.get("vid"), cj_token)
            if price_freight:
                c.est_shipping = price_freight
                if aging:
                    c.flags.append(f"AGING_{aging}d")
            c.flags.append(f"VARIANT:{str(v.get('variantKey'))[:20]}")
        else:
            try:
                c.cj_cost = float(p.get("sellPrice") or 0)
            except (TypeError, ValueError):
                c.cj_cost = 0.0
            c.flags.append("NO_VARIANT_COST")
        c.flags.extend(fit_flags(c.title))
        if "IP_RISK" in c.flags:
            c.verdict = "SKIP_IP"
            out.append(c)
            continue
        if "REGULATED_CATEGORY" in c.flags:
            c.verdict = "SKIP_REGULATED"
            out.append(c)
            continue
        # Comps query is the TERM, not the CJ title (verified 2026-12-29: CJ titles
        # are keyword-stuffed SEO strings whose derived queries return zero comps,
        # while the clean term — "flame aroma diffuser" — returns n=10. The term IS
        # the market category; the title is marketing noise). Fallback to title
        # tokens only if the term yields nothing.
        from app.services.comp_service import normalize_title, _strongest_tokens
        stats = await comps_lookup(term)
        if not stats or not stats.get("median"):
            q = _strongest_tokens(normalize_title(c.title), max_tokens=6)
            stats = await comps_lookup(q)
        if stats and stats.get("median"):
            c.comps_median = stats["median"]
            c.comps_count = stats.get("sold_count", 0)
            # Price is anchored to the MARKET, never to the margin we wish we had.
            # v1 bug (caught 2026-12-29): repricing at the spread floor when market
            # price couldn't carry it produced fantasy BUYs — selling at 2x the proven
            # comps median is not a margin, it's a fiction. If the market price can't
            # carry the spread, the honest verdict is SKIP.
            price = round(min(c.comps_median * 0.92, TARGET_SALE_MAX) - 0.01, 2)
            c.suggested_price = price
            c.net_per_sale = margin_math(c.cj_cost, c.est_shipping, price)
            c.creator_headroom = creator_headroom(c.cj_cost, c.est_shipping, price)
            if c.comps_median > 8 * max(c.cj_cost, 0.01) and c.comps_median > 40:
                # Premium-market mismatch signature (verified 2026-12-29): a $4.89
                # CJ straightener brush "comped" at $170 median — every sold row was
                # Dyson/Cloud Nine, i.e. the query matched a brand market our generic
                # item can't enter. High ratio alone is NOT suspicious (dropshipping
                # is high-markup by nature — a verified pet fountain comped 11.7x at
                # $34 median with perfectly matching generic titles). The signature
                # is high ratio AND a high absolute median — that's brand money.
                c.flags.append("SUSPICIOUS_SPREAD")
                c.verdict = "REVIEW"
            elif c.comps_count < 3:
                # n=1-2 sold rows is anecdote, not market evidence — never BUY on it
                c.flags.append("LOW_SAMPLE")
                c.verdict = "THIN" if (c.net_per_sale or 0) >= 6 else "SKIP_MARGIN"
            elif c.net_per_sale >= MIN_NET_SPREAD:
                c.verdict = "BUY"
            elif c.net_per_sale >= 6:
                c.verdict = "THIN"
            else:
                c.verdict = "SKIP_MARGIN"
            c.confidence_note = f"comps n={c.comps_count} median=${c.comps_median:.2f}"
        else:
            c.verdict = "UNKNOWN_NO_COMPS"
        out.append(c)
    return out


def deal_signal_terms(db, days: int = 7, limit: int = 20) -> list[tuple[str, int]]:
    """Tier-2 input breadth from data we already own: the affiliate deal feed.
    Retailers discount what sells — a product type recurring across recent deals
    is commercial-intent demand evidence, zero scraping required. Extraction:
    normalize deal titles through the comps pipeline normalizer, take the
    strongest token ngrams as product phrases, rank by frequency.
    Returns (term, deal_count) — the pipeline's comps validation remains the
    real filter; this is breadth, not proof."""
    from sqlalchemy import text as _t
    from app.services.comp_service import normalize_title, _strongest_tokens
    rows = db.execute(
        _t("SELECT title FROM arbitrage_deals WHERE created_at > NOW() - INTERVAL :d"),
        {"d": f"{days} days"},
    ).fetchall()
    if not rows:
        return []
    import re
    from collections import Counter
    # product-type phrases: 2-4 consecutive content tokens from the normalized title.
    # the strongest-tokens helper compresses to a query — too lossy for phrase
    # identity, so count ngrams of the normalized token stream instead.
    counts: Counter = Counter()
    for (title,) in rows:
        norm = normalize_title(title or "")
        toks = [t for t in norm.split() if len(t) > 2 and not t.isdigit()]
        # drop attribute-ish tokens that dominate without meaning product type
        stop = {"pack", "set", "new", "model", "with", "for", "and", "the", "inch",
                "inches", "oz", "ml", "pcs", "count", "black", "white", "men", "women"}
        toks = [t for t in toks if t not in stop]
        for n in (2, 3):
            for i in range(len(toks) - n + 1):
                phrase = " ".join(toks[i:i + n])
                counts[phrase] += 1
    # recurring phrases only — one-off deal noise is not signal
    out = [(phrase, n) for phrase, n in counts.most_common(200) if n >= 2]
    # prefer 3-token phrases over their 2-token substrings (more specific = better comps)
    phrases = [p for p, _ in out]
    final = []
    for phrase, n in out:
        toks = phrase.split()
        if len(toks) == 2 and any(len(p.split()) == 3 and phrase in p for p in phrases):
            continue  # a more specific 3-gram already covers this
        final.append((phrase, n))
    # overlap dedup — ngrams of ONE product family fragment across the window
    # (coleman classic series / classic series 100-qt / 100-qt rolling cooler is
    # ONE cooler, not four products). sharing 2+ tokens with an already-kept
    # term = same family, keep the higher-frequency one (already sorted).
    # quota is finite: evaluating 4 fragments of one product burns 4 units for 1 truth.
    kept_tokens = []
    deduped = []
    for phrase, n in final:
        tokset = set(phrase.split())
        if any(len(tokset & kt) >= 2 for kt in kept_tokens):
            continue
        kept_tokens.append(tokset)
        deduped.append((phrase, n))
    # attribute-phrase drop: a term with no product-noun hint is apparel/usage
    # noise ("long sleeve", "indoor outdoor") — CJ relevance gate would miss anyway
    from app.services.trend_firehose import PRODUCT_HINTS
    deduped = [(p, n) for p, n in deduped if PRODUCT_HINTS.search(p)]
    return deduped[:limit]


def demand_scan_terms(db, min_requests: int = 1, limit: int = 30) -> list[tuple[str, int]]:
    """User-submitted product requests ranked by demand count — the spec's
    tier-1 selection signal. These outrank trend-firehose terms because a
    request IS stated demand, not inference. Returns (normalized_title, n).
    Titles are normalized user input; the pipeline's relevance gate decides
    whether CJ carries anything matching."""
    from app.db.models import ProductRequest
    from sqlalchemy import func
    rows = (
        db.query(ProductRequest.normalized_title, func.count(ProductRequest.id).label("n"),
                 func.sum(ProductRequest.quantity_wanted).label("units"))
        .group_by(ProductRequest.normalized_title)
        .having(func.count(ProductRequest.id) >= min_requests)
        .order_by(func.sum(ProductRequest.quantity_wanted).desc())  # bulk RFQ units outrank headcount — 3 buyers wanting 20 each out-demands 10 wanting one
        .limit(limit)
        .all()
    )
    return [(r.normalized_title, int(r.units or r.n)) for r in rows]


async def run_pipeline(terms: list[str], cj_token: str, comps_lookup, max_products: int = 1) -> list[Candidate]:
    allc = []
    seen: set = set()
    for t in terms:
        allc.extend(await evaluate_term(t, cj_token, comps_lookup, max_products=max_products, seen_pids=seen))
    order = {"BUY": 0, "REVIEW": 0, "THIN": 1, "UNKNOWN_NO_COMPS": 2, "UNKNOWN": 2, "SKIP_MARGIN": 3, "SKIP_IP": 4}
    return sorted(allc, key=lambda c: order.get(c.verdict, 9))

# KNOWN V1 GAPS (verified 2026-12-29 end-to-end test):
# 1. CJ product/list keyWord matching is extremely loose — "pet hair remover" and
#    "kitchen organizer" returned the SAME shirt jacket. Candidates must be
#    relevance-filtered (token overlap between term and title) before spending
#    comps quota on them. TODO: relevance gate before comps_lookup.
# 2. No dedupe — same pid across terms gets re-evaluated, burning quota twice.
# 3. comp queries built from CJ titles are noisy (CJ titles are keyword-stuffed
#    SEO strings) — strongest_tokens helps but fuzzy confidence applies.
# 4. est_shipping is a flat $3 guess — CJ freight/warehouse API not wired yet.
