"""Canonical retailer keys — shared by every ingestion pipeline.

Before this module each network client slugged advertiser names its own way:
the Impact fallback only replaced spaces, so punctuation leaked into keys
("giftcards.com", "Dream Pairs, Bruno Marc, Nortiv 8 & Allswift Shoes") and
the same merchant persisted under several keys, fragmenting retailer pages
and stats. Resolution order:

1. exact-match table (case/whitespace-insensitive)
2. substring fragment table — network campaign names are verbose
   ("Stylevana Affiliate Program") so fragments, not full names, are the norm
3. punctuation-stripping slug fallback

New merchants should get an explicit entry here rather than relying on the
slug fallback — the fallback is a safety net, not a naming scheme.
"""
import re

# Exact match (after lowercasing + strip) → canonical key
_EXACT_MAP = {
    # majors
    "amazon": "amazon",
    "amazon.com": "amazon",
    "walmart": "walmart",
    "walmart.com": "walmart",
    "target": "target",
    "target.com": "target",
    "ebay": "ebay",
    "best buy": "best_buy",
    "bestbuy.com": "best_buy",
    "newegg": "newegg",
    "newegg.com": "newegg",
    "costco": "costco",
    "costco.com": "costco",
    "wayfair": "wayfair",
    "wayfair.com": "wayfair",
    "macys": "macys",
    "macy's": "macys",
    "macy's inc.": "macys",
    "kohl's": "kohls",
    "kohls": "kohls",
    "sephora": "sephora",
    "nordstrom": "nordstrom",
    "adidas": "adidas",
    "nike": "nike",
    "puma": "puma",
    "levi's": "levis",
    "levi strauss": "levis",
    "reebok": "reebok",
    "warby parker": "warby_parker",
    "dyson": "dyson",
    "irobot": "irobot",
    "hellofresh": "hellofresh",
    "godaddy": "godaddy",
    "office depot": "office_depot",
    "officedepot": "office_depot",
    "verizon": "verizon",
    "shein": "shein",
    "fashion nova": "fashion_nova",
    "home depot": "home_depot",
    "the home depot": "home_depot",
    "apple": "apple",
    "hp": "hp",
    "lg": "lg",
    "woot": "woot",
    # giftcards.com variants seen in prod (dotted vs underscored)
    "giftcards.com": "giftcards",
    "giftcards_com": "giftcards",
    "giftcards": "giftcards",
    # multi-brand shoe campaigns (CJ + Impact both carry it, verbose punctuation)
    "dream pairs, bruno marc, nortiv 8 & allswift shoes": "dream_pairs",
    "dream_pairs,_bruno_marc,_nortiv_8_&_allswift_shoes": "dream_pairs",
    "dream_pairs_bruno_marc_nortiv_8_allswift_shoes": "dream_pairs",
    "dream_pairs": "dream_pairs",
    # network-program verbose names observed in prod rows
    "stylevana affiliate program": "stylevana",
    "stylevana_affiliate_program": "stylevana",
    "stylevana": "stylevana",
    "banggood cj affiliate program": "banggood",
    "banggood_cj_affiliate_program": "banggood",
    "banggood": "banggood",
    "aliexpress - global": "aliexpress",
    "aliexpress_global": "aliexpress",
    "aliexpress": "aliexpress",
    "abbyy europe affiliate program": "abbyy",
    "abbyy_europe_affiliate_program": "abbyy",
    "abbyy usa": "abbyy",
    "abbyy": "abbyy",
    "sharperimage.com": "sharperimage",
    "sharperimage_com": "sharperimage",
    "sharperimage": "sharperimage",
    "sharper image": "sharperimage",
    "h10 hotels us & canada": "h10_hotels",
    "h10_hotels_us_canada": "h10_hotels",
    "h10_hotels": "h10_hotels",
    "frp moto  affiliate": "frp_moto",
    "frp_moto__affiliate": "frp_moto",
    "frp_moto": "frp_moto",
    "adblockultimate.net": "adblockultimate",
    "caribbean affiliate program": "caribbean_hotels",
    "caribbean_affiliate_program": "caribbean_hotels",
    "tiki brand torches, fire pits, fuel & accessories": "tiki_brand",
    "tiki_brand_torches,_fire_pits,_fuel_&_accessories": "tiki_brand",
    "3ina": "3ina",
    # Adorama is a distinct camera retailer — without an exact entry the
    # "ador" substring fragment (lightinthebox/ador.com) swallows it.
    "adorama": "adorama",
    "adorama.com": "adorama",
    "zulily": "zulily",
    "mooncool": "mooncool",
    "autel": "autel",
    "andaseat": "andaseat",
    "allpowers": "allpowers",
}

# Substring fragments → canonical key. Ordered: first hit wins, so keep
# specific fragments above generic ones.
_FRAGMENT_MAP = [
    ("lightinthebox", "ador"),
    ("ador", "ador"),
    ("herbspro", "herbspro"),
    ("herbs pro", "herbspro"),
    ("eufy", "eufy"),
    ("belkin", "belkin"),
    ("lenovo", "lenovo"),
    ("canva", "canva"),
    ("abebooks", "abebooks"),
    ("bark", "barkbox"),
    ("golf", "golf_partner"),
    ("umbra", "umbra"),
    ("wine", "wine_express"),
    ("namecheap", "namecheap"),
    ("envato", "envato"),
    ("invideo", "invideo"),
    ("bistromd", "bistromd"),
    ("bistro", "bistromd"),
    ("night air", "night_air"),
    ("ebrands", "ebrands"),
    ("digitrading", "digitrading"),
    ("sentrypc", "sentrypc"),
    ("spytech", "sentrypc"),
    ("martinic", "martinic"),
    ("vetster", "vetster"),
    ("life360", "life360"),
    ("kin insurance", "kin_insurance"),
    ("sesame", "sesame_care"),
    ("because market", "because_market"),
    ("anthology", "anthology"),
    ("trends furniture", "25home"),
    ("25home", "25home"),
    ("zhuoshi", "diyustom"),
    ("diyustom", "diyustom"),
    ("luxe collective", "luxe_collective"),
    ("mx select", "mx_fitness"),
    ("mxfitness", "mx_fitness"),
    ("elpumps", "elpumps"),
    ("skystra", "skystra"),
    ("utsource", "utsource"),
    ("arbiship", "arbiship"),
    ("leadpages", "leadpages"),
    ("coinsmart", "coinsmart"),
    ("atlasvpn", "atlasvpn"),
    ("peakstar", "atlasvpn"),
    ("mylio", "mylio"),
    ("parzin", "parzin"),
    ("network solutions", "network_solutions"),
    ("web.com", "webdotcom"),
    ("prodege", "mypoints"),
    ("mypoints", "mypoints"),
    ("dun & bradstreet", "dun_bradstreet"),
    ("dnb", "dun_bradstreet"),
    ("dream pairs", "dream_pairs"),
    ("bruno marc", "dream_pairs"),
    ("stylevana", "stylevana"),
    ("banggood", "banggood"),
    ("giftcards", "giftcards"),
    ("aliexpress", "aliexpress"),
    ("abbyy", "abbyy"),
    ("sharperimage", "sharperimage"),
    ("sharper image", "sharperimage"),
    ("h10 hotels", "h10_hotels"),
]

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_PROGRAM_TAIL_RE = re.compile(r"(_affiliate_program|_affiliate|_program)+$")


def canonicalize_retailer(name: str) -> str:
    """Map any advertiser/campaign/retailer display name to one stable key."""
    if not name:
        return "unknown"
    lowered = re.sub(r"\s+", " ", name.lower()).strip()
    # brand apostrophes ("lowe's", "macy’s") are part of the name — drop the
    # apostrophe itself so they slug to "lowes"/"macys", not "lowe_s"
    lowered = lowered.replace("'", "").replace("’", "")
    exact = _EXACT_MAP.get(lowered)
    if exact:
        return exact
    for fragment, key in _FRAGMENT_MAP:
        if fragment in lowered:
            return key
    slug = _SLUG_RE.sub("_", lowered).strip("_")
    slug = _PROGRAM_TAIL_RE.sub("", slug).strip("_")
    return slug or "unknown"
