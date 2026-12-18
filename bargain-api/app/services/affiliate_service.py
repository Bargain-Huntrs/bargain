"""Affiliate link injection service.

Appends affiliate tracking parameters to retailer URLs so the platform
earns commission on qualifying purchases. Falls back to plain URLs if
affiliate IDs are not configured.
"""
import re
import time
import urllib.parse
from typing import Optional

import httpx

from app.core.config import settings
from app.services.affiliate_config import (
    AFFILIATE_TRACKING_MARKERS,
    get_affiliate_config,
)
from app.services.utm_service import add_utm_parameters

# Default UTM parameters applied to every affiliate link so clicks can be
# attributed back to BargainHuntrs regardless of which page generated them.
DEFAULT_UTM_SOURCE = "bargainhuntrs"
DEFAULT_UTM_MEDIUM = "referral"
DEFAULT_UTM_CAMPAIGN = "deal_click"

_AWIN_CACHE_TTL_SECONDS = 300
_awin_programmes_cache: Optional[list[dict]] = None
_awin_cache_timestamp: Optional[float] = None


_AMAZON_ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")
_AMAZON_PRODUCT_PATH_RE = re.compile(r"^/(?:dp|gp/product)/([^/?#]+)")


def is_valid_amazon_asin(asin: str) -> bool:
    return bool(asin and _AMAZON_ASIN_RE.fullmatch(asin))


def amazon_product_url(asin: str) -> str:
    return f"https://www.amazon.com/dp/{asin}" if is_valid_amazon_asin(asin) else ""


def is_broken_amazon_product_url(url: str) -> bool:
    if not url:
        return False
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return False
    host = parsed.netloc.lower()
    if not (host == "amazon.com" or host.endswith(".amazon.com")):
        return False
    match = _AMAZON_PRODUCT_PATH_RE.match(parsed.path)
    return bool(match and not is_valid_amazon_asin(match.group(1)))


def add_amazon_affiliate(url: str, asin: str = "") -> str:
    """Add Amazon Associates tag to an Amazon product URL."""
    if not settings.AMAZON_ASSOCIATES_TAG:
        return url
    if "tag=" in url:
        # Already has an affiliate tag — don't double-tag
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}tag={settings.AMAZON_ASSOCIATES_TAG}"


def add_ebay_affiliate(url: str) -> str:
    """Add eBay Partner Network tracking to an eBay URL."""
    if not settings.EBAY_PARTNER_NETWORK_ID:
        return url
    if "campid=" in url:
        # Already has an eBay campaign ID — don't double-tag
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}campid={settings.EBAY_PARTNER_NETWORK_ID}"


def add_walmart_affiliate(url: str) -> str:
    """Add Walmart affiliate tracking."""
    if not settings.WALMART_AFFILIATE_ID:
        return url
    if "affid=" in url:
        # Already has a Walmart affiliate ID — don't double-tag
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}affid={settings.WALMART_AFFILIATE_ID}"


def add_target_affiliate(url: str) -> str:
    """Add Target affiliate tracking."""
    if not settings.TARGET_AFFILIATE_ID:
        return url
    if "affid=" in url:
        # Already has a Target affiliate ID — don't double-tag
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}affid={settings.TARGET_AFFILIATE_ID}"


def add_bestbuy_affiliate(url: str) -> str:
    """Add Best Buy affiliate tracking."""
    if not settings.BESTBUY_AFFILIATE_ID:
        return url
    if "affid=" in url:
        # Already has a Best Buy affiliate ID — don't double-tag
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}affid={settings.BESTBUY_AFFILIATE_ID}"


def _normalize_domain(domain: str) -> str:
    """Strip www and trailing slash from a domain for matching."""
    d = domain.lower().strip().rstrip("/")
    if d.startswith("www."):
        d = d[4:]
    return d


def _get_url_domain(url: str) -> str:
    """Extract normalized hostname from a URL."""
    try:
        parsed = urllib.parse.urlparse(url)
        return _normalize_domain(parsed.hostname or "")
    except Exception:
        return ""


def _load_awin_programmes() -> list[dict]:
    """Fetch and cache the Awin joined programmes list."""
    global _awin_programmes_cache, _awin_cache_timestamp

    token = get_affiliate_config("AWIN_API_TOKEN")
    publisher_id = get_affiliate_config("AWIN_PUBLISHER_ID")
    if not token or not publisher_id:
        return []

    now = time.time()
    if _awin_programmes_cache is not None and _awin_cache_timestamp and (
        now - _awin_cache_timestamp < _AWIN_CACHE_TTL_SECONDS
    ):
        return _awin_programmes_cache

    try:
        resp = httpx.get(
            f"https://api.awin.com/publishers/{publisher_id}/programmes",
            params={"accessToken": token, "relationship": "joined"},
            timeout=30.0,
        )
        if resp.status_code == 200:
            _awin_programmes_cache = resp.json()
            _awin_cache_timestamp = now
            return _awin_programmes_cache
    except Exception:
        pass

    return _awin_programmes_cache or []


def _find_awin_advertiser_id(url: str) -> Optional[int]:
    """Find the Awin advertiser ID whose domains match the URL."""
    target_domain = _get_url_domain(url)
    if not target_domain:
        return None

    programmes = _load_awin_programmes()
    for prog in programmes:
        prog_id = prog.get("id")
        if not prog_id:
            continue

        domains: set[str] = set()
        display_url = prog.get("displayUrl", "")
        if display_url:
            try:
                domains.add(_normalize_domain(urllib.parse.urlparse(display_url).hostname or ""))
            except Exception:
                pass

        for domain_entry in prog.get("validDomains", []):
            domain = domain_entry.get("domain", "") if isinstance(domain_entry, dict) else domain_entry
            if domain:
                domains.add(_normalize_domain(domain))

        if target_domain in domains:
            return int(prog_id)

    return None


def add_awin_affiliate(url: str) -> str:
    """Convert a URL into an Awin deeplink if the merchant is in a joined programme."""
    publisher_id = get_affiliate_config("AWIN_PUBLISHER_ID")
    if not publisher_id:
        return url

    advertiser_id = _find_awin_advertiser_id(url)
    if not advertiser_id:
        return url

    encoded = urllib.parse.quote(url, safe="")
    return (
        f"https://www.awin1.com/cread.php?"
        f"awinmid={advertiser_id}&awinaffid={publisher_id}&p={encoded}"
    )


def detect_retailer(url: str) -> str:
    """Detect the retailer from a URL. Returns lowercase retailer name or ''."""
    if not url:
        return ""
    url_lower = url.lower()
    if "amazon." in url_lower:
        return "amazon"
    if "ebay." in url_lower:
        return "ebay"
    if "walmart." in url_lower:
        return "walmart"
    if "target." in url_lower:
        return "target"
    if "bestbuy." in url_lower or "best buy" in url_lower:
        return "bestbuy"
    return ""



AGGREGATOR_DOMAINS = ("slickdeals.net", "dansdeals.com", "techbargains.com",
                      "bensbargains.com", "dealnews.com")


# Retailer slug -> homepage domain, for aggregator-URL remediation when the
# deal/coupon row names a retailer but only carries a slickdeals-style link.
# Keys are normalized to lowercase alphanumerics ("lowe's" -> "lowes").
RETAILER_HOME_DOMAINS = {
    "amazon": "amazon.com",
    "walmart": "walmart.com",
    "ebay": "ebay.com",
    "lg": "lg.com",
    "homedepot": "homedepot.com",
    "newegg": "newegg.com",
    "apple": "apple.com",
    "kohls": "kohls.com",
    "lowes": "lowes.com",
    "target": "target.com",
    "bestbuy": "bestbuy.com",
    "hp": "hp.com",
    "asus": "asus.com",
    "woot": "woot.com",
    "costco": "costco.com",
    "acer": "acer.com",
    "eufy": "eufy.com",
    "sony": "sony.com",
    "samsung": "samsung.com",
    "adorama": "adorama.com",
    "lenovo": "lenovo.com",
    "dell": "dell.com",
    "sharperimage": "sharperimage.com",
    "microsoft": "microsoft.com",
    "staples": "staples.com",
    "macys": "macys.com",
    "nike": "nike.com",
    "samsclub": "samsclub.com",
    "officedepot": "officedepot.com",
    "dickssportinggoods": "dickssportinggoods.com",
    "basspro": "basspro.com",
    "ulta": "ulta.com",
    "chewy": "chewy.com",
    "gamestop": "gamestop.com",
    "temu": "temu.com",
    "underarmour": "underarmour.com",
    "newbalance": "newbalance.com",
    "adidas": "adidas.com",
    "aliexpress": "aliexpress.com",
}


def retailer_homepage_url(retailer: str) -> str:
    """Homepage URL for a known retailer slug, else "".

    Used to replace aggregator click-out URLs we can't rewrite to a product:
    sending the user to the retailer's tagged homepage monetizes the session
    instead of handing the click (and commission) to a competitor.
    """
    import re as _re
    key = _re.sub(r"[^a-z0-9]", "", (retailer or "").lower())
    domain = RETAILER_HOME_DOMAINS.get(key)
    return f"https://www.{domain}/" if domain else ""


def is_aggregator_url(url: str) -> bool:
    """True when the URL points at a deal blog/aggregator rather than a
    retailer — clicking it hands our traffic (and the commission) to a
    competitor."""
    url_lower = (url or "").lower()
    return any(d in url_lower for d in AGGREGATOR_DOMAINS)


def remediate_aggregator_url(url: str, retailer: str = "", title: str = "") -> str:
    """Rewrite an aggregator deal-post URL into a monetized retailer link.

    The slickdeals/dansdeals RSS feeds carry no direct retailer URLs and
    their outbound /click endpoint is bot-walled (403 — honored, not fought).
    But the deal post tells us the retailer and the product: for Amazon
    items, a tagged search URL monetizes the session (Amazon Associates
    pays on qualifying purchases site-wide) and almost always surfaces the
    exact product first, since deal titles are highly specific. Anything
    we can't monetize this way is returned unchanged — no worse than before.
    """
    if not url or not is_aggregator_url(url):
        return url
    if (retailer or "").lower() != "amazon" or not settings.AMAZON_ASSOCIATES_TAG:
        return url

    # Distill the deal title into search terms: strip prices, promo noise,
    # and bracketed asides; keep the first ~8 alphanumeric keyword tokens.
    import re as _re
    t = _re.sub(r"\$\d+\.?\d*", " ", title or "")
    t = _re.sub(r"(?i)\b\d+\s*%\s*off\b|promo\s*code\s*\w+|w/\s*prime|free\s*shipping[^,]*|coupon", " ", t)
    t = _re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t)
    words = [w for w in _re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", t) if len(w) > 1][:8]
    if len(words) < 2:
        return url
    q = urllib.parse.quote_plus(" ".join(words))
    return f"https://www.amazon.com/s?k={q}&tag={settings.AMAZON_ASSOCIATES_TAG}"


# Social/chat preview crawlers and bots — these hit shared /d/{id} links and
# log "clicks" no human made (~90% of logged clicks were these).
BOT_USER_AGENT_MARKERS = (
    "facebookexternalhit", "facebot", "twitterbot", "xbot", "slackbot",
    "discordbot", "whatsapp", "linkedinbot", "pinterest", "telegrambot",
    "googlebot", "bingbot", "baiduspider", "duckduckbot", "applebot",
    "yandexbot", "redditbot", "tiktokbot", "crawler", "spider", "bot/",
    "headlesschrome", "lighthouse", "pagespeed", "uptimerobot",
    "python-requests", "curl/", "wget/", "postmanruntime", "httpx",
    "node-fetch", "axios/", "okhttp", "java/",
)


def is_bot_user_agent(user_agent: str) -> bool:
    """True when the UA is a known crawler/preview bot or empty."""
    ua = (user_agent or "").strip().lower()
    if not ua:
        return False  # empty UA is ambiguous — count it
    return any(m in ua for m in BOT_USER_AGENT_MARKERS)


# Click-ID attribution params per network — lets conversion reports map a
# network-reported action back to the affiliate_clicks row that caused it.
_CJ_CLICK_HOSTS = ("jdoqocy.com", "kqzyfj.com", "tkqlhce.com", "dpbolvw.com",
                   "anrdoezrs.net", "cj.com")


def attach_click_subid(affiliate_url: str, click_id) -> str:
    """Append our click-row ID as the network's sub-id param so conversion
    reports (Impact SubId1, CJ sid) can be joined back to affiliate_clicks.
    Only attaches to known network tracking hosts — raw retailer URLs and
    Amazon links are returned unchanged (Amazon doesn't support subids).
    """
    if not affiliate_url or not click_id:
        return affiliate_url
    try:
        host = urllib.parse.urlparse(affiliate_url).netloc.lower()
    except Exception:
        return affiliate_url
    if not host:
        return affiliate_url
    subid = str(click_id)
    try:
        from app.services.impact_affiliate import is_impact_link
        if is_impact_link(affiliate_url):
            return affiliate_url + ("&" if "?" in affiliate_url else "?") + f"subId1={subid}"
    except Exception:
        pass
    if any(host == d or host.endswith("." + d) for d in _CJ_CLICK_HOSTS):
        return affiliate_url + ("&" if "?" in affiliate_url else "?") + f"sid={subid}"
    return affiliate_url


def add_affiliate_tag(url: str, retailer: str = "", asin: str = "") -> str:
    """Auto-detect retailer from URL and apply the correct affiliate tag.

    Tries Impact.com affiliate links first (for supported retailers like
    Walmart, ADOR, Eufy, etc.), then falls back to direct affiliate tags
    (Amazon Associates, eBay Partner Network, etc.).

    Falls back to the plain URL when no affiliate ID is configured or the
    retailer is unsupported.
    """
    if not url:
        return url

    # Don't affiliate-tag deal aggregator URLs — they're not retailer sites
    aggregator_domains = ["slickdeals.net", "dansdeals.com", "techbargains.com",
                          "bensbargains.com", "dealnews.com"]
    url_lower = url.lower()
    if any(domain in url_lower for domain in aggregator_domains):
        return url

    detected = retailer.lower() if retailer else detect_retailer(url)

    # Try Impact.com first (covers Walmart, ADOR, Eufy, Lenovo, etc.)
    try:
        from app.services.impact_affiliate import add_impact_affiliate, is_impact_link
        # Already an Impact tracking link — return as-is so the deep link
        # isn't destroyed by re-wrapping or direct-tag appending.
        if is_impact_link(url):
            return url
        # Already affiliate-wrapped by another network (CJ click hosts,
        # Rakuten linksynergy, Awin deeplinks, Skimlinks, Amazon/eBay/
        # retailer tags) — never re-wrap. A second tracker destroys the deep
        # link: e.g. a CJ clickUrl for "AliExpress - Global" would
        # substring-match the Impact AliExpress campaign by retailer name
        # and get swapped for a generic Impact link.
        if any(marker in url_lower for marker in AFFILIATE_TRACKING_MARKERS):
            return add_utm_parameters(
                url,
                DEFAULT_UTM_SOURCE,
                DEFAULT_UTM_MEDIUM,
                DEFAULT_UTM_CAMPAIGN,
            )
        impact_url = add_impact_affiliate(url, detected)
        if impact_url != url:
            return impact_url
    except Exception:
        pass

    # Fall back to direct affiliate tags
    if detected == "amazon":
        return add_amazon_affiliate(url, asin)
    if detected == "ebay":
        return add_ebay_affiliate(url)
    if detected == "walmart":
        return add_walmart_affiliate(url)
    if detected == "target":
        return add_target_affiliate(url)
    if detected == "bestbuy":
        return add_bestbuy_affiliate(url)

    # Fall back to Awin for any other joined merchant
    awin_url = add_awin_affiliate(url)
    if awin_url != url:
        tagged = awin_url
    else:
        tagged = url

    # Ensure every outgoing affiliate link carries UTM tracking parameters.
    # Existing utm_source/utm_medium are preserved; utm_campaign is always set.
    return add_utm_parameters(
        tagged,
        DEFAULT_UTM_SOURCE,
        DEFAULT_UTM_MEDIUM,
        DEFAULT_UTM_CAMPAIGN,
    )
