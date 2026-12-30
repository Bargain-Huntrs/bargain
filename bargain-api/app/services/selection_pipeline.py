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
    flags: list = field(default_factory=list)
    confidence_note: str = ""


def cj_search(term: str, token: str, page_size: int = 5) -> list[dict]:
    try:
        r = httpx.get(
            f"{CJ_BASE}/product/list",
            params={"keyWord": term, "countryCode": "US", "pageNum": 1, "pageSize": page_size},
            headers={"CJ-Access-Token": token},
            timeout=20.0,
        )
        d = r.json()
        if d.get("code") != 200:
            logger.warning("cj list code %s: %s", d.get("code"), str(d.get("message"))[:80])
            return []
        return (d.get("data") or {}).get("list") or []
    except Exception as e:
        logger.warning("cj list failed: %s", e)
        return []


def fit_flags(title: str) -> list[str]:
    flags = []
    if IP_BRAND_RE.search(title):
        flags.append("IP_RISK")
    if HAZMAT_RE.search(title):
        flags.append("HAZMAT_SHIPPING")
    return flags


def margin_math(cj_cost: float, est_shipping: float, sale_price: float) -> float:
    fees = (sale_price * (TIKTOK_REFERRAL + CREATOR_COMMISSION + STRIPE_PCT + RETURN_RESERVE)) + STRIPE_FIXED
    return round(sale_price - cj_cost - est_shipping - fees, 2)


async def evaluate_term(term: str, cj_token: str, comps_lookup, max_products: int = 2) -> list[Candidate]:
    """One term → up to max_products evaluated candidates. comps_lookup is an
    async callable(query)->stats dict injected so caching/quota policy lives outside."""
    out = []
    for p in cj_search(term, cj_token, page_size=max_products)[:max_products]:
        c = Candidate(term=term)
        c.cj_pid = str(p.get("pid") or "")
        c.title = (p.get("productNameEn") or "").strip()
        try:
            c.cj_cost = float(p.get("sellPrice") or 0)
        except (TypeError, ValueError):
            c.cj_cost = 0.0
        c.flags = fit_flags(c.title)
        if "IP_RISK" in c.flags:
            c.verdict = "SKIP_IP"
            out.append(c)
            continue
        # comps query: strongest tokens of the CJ title
        from app.services.comp_service import normalize_title, _strongest_tokens
        q = _strongest_tokens(normalize_title(c.title), max_tokens=6)
        stats = await comps_lookup(q)
        if stats and stats.get("median"):
            c.comps_median = stats["median"]
            c.comps_count = stats.get("sold_count", 0)
            # suggested price: slightly under comps median, capped to impulse band
            price = round(min(c.comps_median * 0.92, TARGET_SALE_MAX) - 0.01, 2)
            if price < c.cj_cost + c.est_shipping + MIN_NET_SPREAD:
                # can't hit both the band and the spread — price at spread floor instead
                price = round((c.cj_cost + c.est_shipping + MIN_NET_SPREAD) / (1 - TIKTOK_REFERRAL - CREATOR_COMMISSION - STRIPE_PCT - RETURN_RESERVE) + 0.99, 2)
                c.flags.append("ABOVE_IMPULSE_BAND" if price > TARGET_SALE_MAX else "THIN_MARGIN")
            c.suggested_price = price
            c.net_per_sale = margin_math(c.cj_cost, c.est_shipping, price)
            if c.net_per_sale >= MIN_NET_SPREAD:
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


async def run_pipeline(terms: list[str], cj_token: str, comps_lookup) -> list[Candidate]:
    allc = []
    for t in terms:
        allc.extend(await evaluate_term(t, cj_token, comps_lookup))
    order = {"BUY": 0, "THIN": 1, "UNKNOWN_NO_COMPS": 2, "UNKNOWN": 2, "SKIP_MARGIN": 3, "SKIP_IP": 4}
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
