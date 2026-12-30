"""Trend firehose — free demand signals feeding tier-2 product selection.

Collectors (all $0):
  - Google Trends daily trending searches (RSS, no auth)
  - Amazon Movers & Shakers (best-effort scrape; bot-walled often — degrades gracefully)
  - TikTok Creative Center trends are browser-gated; left to a later browser-automation pass.

Output: normalized signal dicts {source, term, rank, traffic, raw} that downstream
fit-scoring (weight/batteries/IP/comps spread) filters into listing candidates.

Spec: docs/DROPSHIP_MACHINE_SPEC.md §4 tier 2.
"""

import logging
import re
import xml.etree.ElementTree as ET
import urllib.request
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
HT = "{https://trends.google.com/trending/rss}"

# shopping-product vocabulary filter — trend signals are mostly news/celebrity/sports;
# we only want terms that plausibly map to a physical purchasable product
PRODUCT_HINTS = re.compile(
    r"\b(lamp|light|organizer|charger|cable|kitchen|blender|maker|brush|massager|"
    r"humidifier|vacuum|mop|strainer|peeler|slicer|bottle|cup|mug|pillow|blanket|"
    r"speaker|earbuds|headphones|watch|ring|necklace|bracelet|backpack|wallet|"
    r"toy|game|puzzle|pet|dog|cat|garden|plant|tool|drill|screwdriver|flashlight|"
    r"led|strip|mirror|scale|thermometer|camera|projector|fan|heater|slippers|"
    r"waterproof|portable|mini|wireless|electric|rechargeable|magnetic|foldable)\b",
    re.I,
)

# hard-exclude: people, teams, media titles, events — cheap heuristic v1
NONPRODUCT_HINTS = re.compile(
    r"\b(vs|score|nfl|nba|mlb|nhl|ufc|wwe|election|president|senate|concert|"
    r"tour tickets|season|episode|trailer|movie|film|album|lyrics|died|death|"
    r"arrested|lawsuit|verdict|stock|earnings|crypto|bitcoin)\b",
    re.I,
)


def _fetch(url: str, timeout: int = 15) -> Optional[bytes]:
    try:
        req = urllib.request.Request(url, headers=UA)
        return urllib.request.urlopen(req, timeout=timeout).read()
    except Exception as e:
        logger.warning("firehose fetch failed %s: %s", url, e)
        return None


def google_trends_daily(geo: str = "US", limit: int = 40) -> List[Dict]:
    """Google Trends daily trending searches — public RSS."""
    raw = _fetch(f"https://trends.google.com/trending/rss?geo={geo}")
    if not raw:
        return []
    out = []
    try:
        root = ET.fromstring(raw)
        for i, item in enumerate(root.iter("item")):
            title = item.findtext("title") or ""
            traffic = item.findtext(f"{HT}approx_traffic") or ""
            if i >= limit:
                break
            out.append({
                "source": "google_trends_daily",
                "term": title.strip(),
                "rank": i + 1,
                "traffic": traffic,
                "product_like": bool(PRODUCT_HINTS.search(title)) and not NONPRODUCT_HINTS.search(title),
            })
    except ET.ParseError as e:
        logger.warning("trends rss parse failed: %s", e)
    return out


def amazon_movers_shakers(category: str = "kitchen", limit: int = 20) -> List[Dict]:
    """Best-effort scrape of Amazon Movers & Shakers. Frequently bot-walled —
    returns [] gracefully; serious collection needs the browser harness."""
    slug = {
        "kitchen": "kitchen-dining/289913",
        "home": "garden/2863355021",
        "toys": "toys-and-games/165793011",
    }.get(category, "kitchen-dining/289913")
    raw = _fetch(f"https://www.amazon.com/gp/movers-and-shakers/{slug}")
    if not raw:
        return []
    html = raw.decode("utf-8", "ignore")
    # product titles live in aria-labels / alt attributes of the grid — fragile regex v1
    titles = re.findall(r'alt="([^"]{15,120})"', html)
    out = []
    seen = set()
    for t in titles:
        t = t.strip()
        if t in seen or len(out) >= limit:
            continue
        seen.add(t)
        out.append({"source": "amazon_movers_shakers", "term": t, "rank": len(out) + 1,
                    "traffic": "", "product_like": True})
    return out


def collect_all() -> Dict:
    gt = google_trends_daily()
    ms = amazon_movers_shakers()
    product_signals = [s for s in gt if s["product_like"]] + ms
    return {
        "google_trends_total": len(gt),
        "amazon_ms_total": len(ms),
        "product_signals": product_signals,
        "note": "product_like is a cheap regex v1 — downstream comps validation is the real filter",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(collect_all(), indent=2)[:4000])
