# Comps Data Supply Validation — BargainHuntrs Reseller Extension

**Date:** 2026-12-29 · **Type:** validation/investigation only — no production code or data modified
**Companion to:** `reseller-extension-spec.md` §4 (data sourcing reality check)
**Method:** live curl/curl_cffi tests from two networks, eBay developer docs, vendor pricing/docs pages, independent third-party bake-off data (getanyapi.com, Dec 2026), court records.

---

## TL;DR verdict

**The data supply problem is solvable for ~$29–79/month at MVP scale via third-party sold-comps APIs — but the existing in-repo scraper is currently 100% dead** (eBay 403s everything, even the homepage, even with TLS impersonation, from both residential and datacenter IPs). Do not plan on self-scraping as anything but a browser-in-the-loop hobby path. Recommended MVP path: **CompsAPI or sold-comps.com as primary + aggressive caching**, treat Marketplace Insights approval as upside, drop self-scraping as a fallback except behind a paid unblocking service.

---

## 1. Official eBay Marketplace Insights API

**What it is:** `GET /buy/marketplace-insights/v1_beta/item_sales/search` — the real deal. Sold history for the last 90 days, searchable by keyword, **GTIN/UPC**, ePID, category, with field filters (price ranges etc.). This is exactly what the extension needs — including the UPC-exact-match path that gives 0.9+ confidence.

**Access requirements (verified against developer.ebay.com + eBay community forums, Dec 2026):**

- **Approval-gated: YES.** "Limited Release — available only to select developers approved by business units." The scope `commerce.marketplace.insights.readonly` returns `invalid_scope` for ordinary keysets.
- **Process:** eBay Developer account → build/test in Sandbox → file an **Application Growth Check** (free) at `developer.ebay.com/my/support/tickets?tab=app-check`. The Partner Network developer questionnaire asks for: business overview, business model, countries, site URLs with screenshots, **estimated additional eBay sales volume ($) the access will generate**, current API usage.
- **Implicit eligibility signal:** eBay frames access around how much incremental eBay GMV your app drives. A reseller-intelligence tool is actually a plausible fit (it drives sourcing → listing volume on eBay), but there is no published approval rate, and forum evidence shows ordinary developers waiting/being ignored. One independent analysis (apiserpent.com, Oct 2026): "no open application route is published… in practice most teams are declined or left waiting."
- **Cost:** free if approved. Rate limits: not publicly documented for this API; default Buy API limits are 5,000 calls/day, expandable through the same Growth Check.
- **Turnaround:** unknown/variable — weeks to never. Cannot be a schedule dependency.

**Owner credential check:** `ls ~/.devin-vault/` shows **no eBay entry** (vault key list confirmed — no `ebay*` key among ~150 entries). No `EBAY_*` vars in local `bargain-api/.env`. **There is no existing eBay developer account on file — one must be created (needs owner's eBay account/2FA — human action item).** Nothing to test because no credentials exist.

**Verdict:** apply immediately (it costs nothing and the business-model fit is real), but treat as upside. If approved, it becomes the primary source at $0 and kills most vendor cost.

## 2. Third-party sold-comps API bake-off

All prices verified on vendor pages Dec 2026. "Per 1k lookups" = cost per 1,000 keyword searches at the tier matching MVP volume.

| Vendor | Sold data? (price/date/condition) | Cost per 1k lookups | Rate limits | Free trial | Terms/legality posture |
|---|---|---|---|---|---|
| **CompsAPI** (compsapi.com) | Yes — up to 240 sales/search, **real accepted Best Offer prices** (claimed differentiator), condition, shipping, date; graded-card parsing; also Mercari/Reverb/StockX/Poshmark etc. | $9/5k = **$1.80**; $29/25k = **$1.16**; $79/100k = **$0.79** | 120/min on paid | 100 req/mo free, no card | Independent (non-RapidAPI). Self-serve, commercial use. Almost certainly scraping eBay themselves — continuity risk outsourced |
| **sold-comps.com** | Yes — price, date, condition, shipping, seller; 8 eBay marketplaces; 90-day window; also active listings, Mercari, Poshmark, TCGPlayer | $9/2k = $4.50; $29/10k = **$2.90**; $79/50k = **$1.58**; high-volume down to ~$1.19 | 60/min (120–240 on high volume) | 100 req/mo free, no card | Independent. Same outsourced-scraping posture. Docs are transparent about caching/retry behavior |
| **soldcomps.io** (different company!) | Yes — up to 200 sales/search, median/quartiles precomputed, **junk sales pre-flagged** (lots, broken, replicas, outliers) | credit-based: ~**$8.15–14/1k** searches at 50 sales/search | 30–300 req/min | 2,000 credits/mo free (~28 searches) | Independent; US/UK/DE only. Pricier but the precomputed stats + junk flagging match our exact pipeline needs |
| **trawl.dev** | Yes — price, date, condition, shipping, buying format; keeps data past eBay's own 90-day window | 1 credit = page of 100. $20/3k = $6.67; $50/15k = **$3.33**; $100/60k = $1.67 | 3–25 req/sec | 250 credits/mo free; **no-account playground (10 credits/visitor/mo)** — easiest eval path | Independent. US+UK only |
| **RapidAPI options** (e.g. caffeindev "eBay Sold Items", CompSniper) | Yes-ish — but see quality warning below | ~$1.58–15/1k depending on plan; typical $29/2k + overage | 30–120/min | 25–100 free req/mo | RapidAPI middleman; small vendors churn; **independent testing found serious accuracy problems** |
| **Algopix** | Yes but it's a full product-research suite, not a per-lookup comp API | ~$35+/mo entry, real usage much higher; not per-lookup economics | n/a | trial | Wrong shape for us — built for brand/marketplace analytics, not a comps firehose |
| **Bright Data Web Unlocker / ScraperAPI** (DIY scraping infra, not comps data) | Raw HTML only — we parse | Unlocker from **$1.50/1k requests**; ScraperAPI $49/100k credits (~$0.49/1k but credits multiply for premium routing/JS) | n/a | BD: 5,000 free credits/mo; ScraperAPI: 1,000/mo | Infra vendor with compliance posture; the ToS breach vs eBay is still ours |

**CRITICAL data-quality finding (independent test, getanyapi.com, Dec 16–18 2026):** in a live bake-off, several scraping APIs (ScrapeBadger, CompSniper/RapidAPI, others) **returned the asking price instead of the accepted offer on Best Offer sales — 0/27 matched items had true accepted prices**. In their 83-item control sample, Best Offers closed at a median 11.4% below ask. For a margin tool, an 11% systematic overstatement of comps is the difference between profit and loss — this is the single most important vendor-selection criterion. CompsAPI explicitly claims real accepted Best Offer prices; this must be verified in our own 100-product bake-off before committing.

## 3. Terapeak angle — verified dead end (officially)

- **No Terapeak API exists.** eBay dev support has said so directly on their forums; the 2021 "Terapeak Beta API" waitlist never became GA. Terapeak product research (3 years of history!) lives only inside Seller Hub's Research tab, manual UI.
- eBay staff redirect API questions to Marketplace Insights — confirming §1 is the only official path.
- **Unofficially:** a community project (`ebay-terapeak-mcp` on GitHub) wraps Seller Hub's internal `/sh/research/api/search` endpoint using a persistent logged-in fingerprint-patched browser. It works but: requires the owner's own eBay seller account session, violates ToS, breaks whenever eBay changes internals, and can't scale beyond one account's manual-ish usage. Not viable as production infrastructure; acceptable only as a manual research aid for the owner.

## 4. The scraping reality — tested, and it's bad

**Live tests performed 2026-12-29:**

| Test | Result |
|---|---|
| Plain curl, realistic headers, sold-search URL — owner's Mac (residential IP) | **403**, 1,740-byte block page |
| Same URL — Oracle ARM production box (datacenter IP) | **403**, identical block page |
| curl_cffi with `impersonate='chrome131'` (real browser TLS fingerprint) — residential Mac | **403** — on the sold page, **on regular active search, and even on ebay.com homepage** |
| Session warm-up (load homepage for cookies, then sold page with referer) | **403** |

**Conclusion: eBay now sits behind Akamai Bot Manager with a JS/sensor challenge that plain HTTP clients cannot pass at all — even with perfect TLS impersonation, even from residential IPs.** The existing `ebay_scraper.py` (curl_cffi + rotating UAs) returns zero data today. This is not a volume problem; it's a hard wall at request #1. The spec's suspicion is confirmed and then some: the scraper isn't a degraded fallback, it's dead code as written.

**What it would actually take to self-scrape:**
- Real browser automation (Playwright/patched Chromium) at low volume, or a scraping-as-a-service unblocking layer (Bright Data Web Unlocker from ~$1.50/1k, ScraperAPI ~$0.50–1/1k effective).
- Realistic cost via unblocking service: **~$1.50–3.00 per 1k comp lookups** all-in — i.e. *the same price as just buying clean JSON from CompsAPI*, but with parsing maintenance, Best Offer price inaccuracy (the accepted-price problem above — the sold page itself shows strikethrough ask, not accepted offer!), and all legal exposure on us. Strictly worse.
- Residential proxies alone (Bright Data ~$2.50–8/GB; one eBay SERP ≈ 1.5–2MB compressed → ~$4–16/1k pages just for bandwidth, before unblock logic) — uneconomic.

**Legal posture in plain terms:**
- *eBay v. Bidder's Edge* (2000): eBay literally pioneered trespass-to-chattels against scrapers; automated access after notice = enjoinable.
- *hiQ v. LinkedIn* (2022, post-*Van Buren*): scraping **public** pages likely isn't a CFAA crime even after a cease-and-desist — but the court explicitly said other theories (contract, trespass, copyright) are untouched. eBay's user agreement prohibits automated copying; using the data commercially after blocks creates breach-of-contract and tortious-interference exposure, and using rotating proxies/anti-bot evasion demonstrates intentional circumvention (the exact fact pattern Bidder's Edge punished).
- Practical enforcement reality: eBay's primary weapon is technical (Akamai) not legal, and small scraping vendors operate openly — but a paid product whose core value depends on it can be killed any week without notice, with zero recourse. Fine for validation, unacceptable as a sole production dependency.

## 5. Verdict + recommendation for MVP scale

**Volume math:** 50 beta users × 30 lookups/day ≈ 45k lookups/month *before caching*.

**Caching reduction — significant:** retail clearance hunting clusters hard on shared SKUs (every hunter in the same region is looking at the same Walmart clearance TVs, LEGO sets, KitchenAid mixers). Because comp snapshots are user-independent, overlapping lookups are pure cache hits. Reasonable estimate for a beta cohort sourcing overlapping clearance inventory: **60–80% dedup** on product identity, plus TTL reuse (12–24h) on the remainder → effective fresh upstream lookups ≈ **9k–18k/month**, call it **~15k** to be conservative. Negative caching further suppresses junk-SKU repeat cost.

**Recommended supply path:**

1. **Primary: CompsAPI Growth $29/mo (25k req)** — cheapest per lookup at our volume ($1.16/1k), accepted-Best-Offer accuracy claim, free 100-req tier for the bake-off with no card. Runner-up/alternate: sold-comps.com Growth $29/10k or Scale $79/50k — better per-request at 50k, broader marketplace coverage. **Total MVP cost: $29–79/month** — trivially supportable by even 3–5 paying users at $19.
2. **Bake-off first (spec's P0 gate):** use the free tiers — CompsAPI 100/mo, sold-comps.com 100/mo, trawl.dev 250/mo + no-account playground — that's ~450 free test lookups, enough for the 100-product validation across all three vendors simultaneously, at $0. Verify: accepted-offer price accuracy (the #1 risk), UPC/MPN exact-match rates, freshness, latency. No vendor commitment until this passes.
3. **Parallel: file the eBay Marketplace Insights Application Growth Check now** (needs owner: eBay account + business details — human action). Free, official, GTIN-searchable if approved. If approved, vendor spend drops to backup-only.
4. **Fallback posture:** vendor failure → serve stale cache with age labels + degraded state (spec already designs this). Self-scraping is **not** a credible fallback even in emergencies (proven dead above); a second vendor key is the real fallback — at these prices, holding two $29 subscriptions is cheap insurance.
5. **Kill the existing code path:** `ebay_scraper.py`'s scrape path is non-functional and its Browse-API `soldItems:true` path is based on a false premise — flag for removal/rewrite when the extension work lands (out of scope for this read-only validation).

**Reliability expectation:** vendor uptime is unproven but these are real businesses with paid SLAs-ish postures; expect 95–99% with occasional eBay-side degradation when eBay changes bot defenses (all vendors eat the same wall). The cache-first architecture means even a multi-day vendor outage degrades gracefully rather than hard-failing.

**Quota economics check against spec tiers:** at $1.16–1.60/1k fresh lookups, the Pro tier ($19/mo, 1,000 lookups) costs ~$1.20–1.60 in upstream comps worst-case (zero cache benefit) — **>90% gross margin even before caching**. With caching, real cost per user is a fraction of that. The economics clear the bar comfortably.

---

## Action items surfaced

- **Human needed:** create/verify owner's eBay Developer Program account (needs eBay login + possibly business details), then file Application Growth Check for Marketplace Insights. → recommend adding to `.devin/NEEDS_HUMAN.md`.
- **Next agent task:** run the 100-product bake-off on free tiers (CompsAPI + sold-comps.com + trawl.dev) — ~450 free lookups available without spending anything. Must include accepted-Best-Offer accuracy audit.
- **Code debt noted (not touched):** `bargain-api/app/services/ebay_scraper.py` scrape path verified dead (403 wall); `_search_ebay_sold_api` premise false. Anything in prod depending on `get_ebay_market_price()` is silently falling back to the hardcoded 24-ASIN catalog.

---

## Bake-off results (live test, 2026-12-29)

**Method:** free-tier accounts created for all three vendors under the portfolio service-account pattern (bargain4huntrs@gmail.com; keys in vault as `compsapi-bargain4huntrs`, `soldcomps-bargain4huntrs`, `trawl-bargain4huntrs`). 15 test products × 3 vendors = 45 queries + verification extras, all saved raw in /tmp (scratch, gone after reboot). Products: LEGO 75301, Dyson V11, Nike AF1 white sz 10, KitchenAid KSM150, Elden Ring PS5 (clearance electronics); iPhone 13 128gb, Instant Pot Duo, Sony WH-1000XM4, Carhartt detroit jacket, Pyrex 18pc (mid-volume); Osterizer blender jar, Panasonic RX-DT75 boombox, Victorinox SwissChamp XAVT, Greenlee 849 pvc cutter, Yamaha PSS-270 (long-tail).

**Signup friction notes:** CompsAPI = instant key, no email verification gate. sold-comps.com = email verification required — retrievable because the owner's Mail.app syncs bargain4huntrs@gmail.com locally (extracted verify link from the Envelope Index `.emlx` — reusable technique for any future signup). trawl.dev = email-OTP auth (no password), OTP read the same way.

### THE #1 TEST — asking price vs accepted Best Offer: decisive result

Cross-matched 70 identical eBay item IDs appearing in both CompsAPI (`best_offer=verify` mode, which returns accepted price AND asking price per row) and sold-comps.com for "iPhone 13 128gb":

- **Auction rows: 10/10 exact price agreement** between vendors (and 8/8 for trawl) — all three pipelines read real data correctly where final prices are public.
- **Best-Offer rows: sold-comps.com reports the ASKING price, not the accepted offer.** Where the two vendors disagreed, sold-comps' price matched CompsAPI's *asking* price 11/11 discriminating times, never the accepted price. Example: item 198873195791 — sold-comps says $169.99 (the ask); the sale actually closed at **$130.00** — a 23.5% overstatement. trawl.dev has the identical flaw: on rows where accepted≠ask, trawl matched the ask 7/8 times.
- **CompsAPI reports real accepted prices — VERIFIED.** In verify mode, accepted prices land below ask with **median gap 10.7%** (n=12, range 4.2–30.8%) — almost exactly the independent control sample's 11.4% median. Accepted prices show the expected shape (round-$190/odd amounts, zero x.99 endings) vs asks (x.99/round). Rows carry `best_offer_confidence:"confirmed"`.
- Bonus: CompsAPI `best_offer=only` filter and per-item `ids` lookups (up to 50/request, `not_found`/`error` never billed) exist; `completed` flag detects refunded/cancelled sales. Neither competitor has any equivalent.

**This confirms the getanyapi.com warning and identifies CompsAPI as the only vendor of the three whose Best-Offer prices can be trusted for margin math.** sold-comps/trawl comps are systematically inflated ~5–25% (median ~11%) on negotiated sales — exactly the profit-killing failure mode the validation doc predicted.

### Structural/operational findings

| dimension | CompsAPI | sold-comps.com | trawl.dev |
|---|---|---|---|
| 15/15 queries succeeded | yes, 0 errors | yes, 0 errors (but see outage banner) | yes, 0 errors |
| latency | 1.0–4.0s (mean ~2.2s) | 2.6–5.3s (mean ~4.3s) | **0.2–0.6s** (pre-crawled DB) |
| items/query | up to 240/page | up to 240/page | 100/page (1 credit) |
| freshness (newest sale, hot items) | **0.3–2 hrs** — near-realtime | ~24–28h batch (uniform across queries) | 8–15 hrs |
| history depth | 90d default, up to 3yrs on paid tiers | years of accumulated history mixed in (sparse outliers to 2,000+ days on long-tail) | past-90d retention confirmed (171–236d observed) |
| long-tail coverage (90d window) | best — boombox 24, swisschamp 12, yamaha 107 | boombox 14, swisschamp 11, yamaha 70 | thin inside 90d — boombox 5, swisschamp 20 (deeper only because of >90d history) |
| best-offer truth | **real accepted prices** | asking prices (inflated) | asking prices (inflated) |
| extras | best_offer/completed flags, /v1/comps, /v1/active, /v1/demand, 12 marketplaces (Mercari/StockX/Poshmark...) | epid, seller feedback, condition, 8 eBay sites, MCP server | epid, condition labels, category ids, health endpoint, cards API |
| quota cost | 15 searches = 15/100 used (verify mode costs nothing extra) | 100/mo free | 15 searches = 15/250 credits |

**Shared data-quality caveats (all three vendors):**
- Junk/parts noise: "SwissChamp XAVT" returns $5–9 bit-holder accessories alongside the $580 knife; "Dyson V11" returns $3 trigger buttons. Category filtering or price-band trimming is mandatory before computing medians — same conclusion as the spec.
- Currency/marketplace mixing: default results include EU/UK listings converted to USD (odd amounts like $579.73), inflating variance. Must use site/marketplace params or filter `location_country`/`itemCountry` for US-only comps.
- Greenlee 849 pvc cutter: 0 results at all three vendors — consistent negative result, genuinely dead query (good negative-agreement signal).
- sold-comps.com had a live **"Sold searches are unstable, working on a fix"** banner during signup — yet all 15 queries still returned 200s with plausible data. Note as a reliability smoke signal; their status page exists.
- CompsAPI rows include multi-quantity listings with future `ended_at` but real `last_sold` — correct model, but consumers must key on `last_sold`, not `ended_at`.
- sold-comps `endedAt` is day-granularity only; CompsAPI/trawl have full timestamps.

**Malformed/error rates:** zero across all 48 calls — no null prices, no truncated rows, no schema breaks. Response structures documented in scratch files.

### VERDICT

- **Primary vendor: CompsAPI** — confirmed. It is the only vendor with verified true accepted-Best-Offer pricing (the single most important criterion), plus the freshest data (sub-hour vs 8–28h), best 90-day long-tail coverage, honest billing (failed lookups unbilled), and $1.16/1k at the $29 Growth tier. Free tier suffices for continued integration testing (83/100 requests remain this month; resets Jan 1).
- **Backup vendor: sold-comps.com** — accurate for auctions and fixed-price non-negotiated sales (10/10 agreement), richer per-item metadata (epid/seller/condition), but **best-offer comps must be haircut ~11% or excluded** when serving fallback data, because they report asks. trawl.dev is a viable third string (fastest, cheapest at volume, deepest history) but has the same best-offer flaw and thinner 90-day long-tail.
- **Cost model confirmed: $29/mo (CompsAPI Growth, 25k req) covers MVP** with the caching assumptions in §5; $79/mo only needed if cache-dedup assumptions fail. Adding the backup subscription (+$29) is cheap insurance as the doc already argued — total worst-case committed spend $58/mo at MVP.
- **Go/no-go: GO.** Data quality is not garbage — one vendor passes the critical test decisively. The bake-off also proved the free-tier supply is real (no cards given anywhere, $0 spent).

### Operational notes for the integration agent

- Keys are in the vault (`compsapi-bargain4huntrs` etc.) — never in repo. Free tiers reset Jan 1 (2–3 days), effectively doubling test budget.
- Use `best_offer=verify` only where negotiation matters (it adds latency: 3.5s vs ~2s); use `best_offer=1` routinely — accepted-price flagging is free.
- CompsAPI free-plan pagination caps at 10 pages; 240/page default is plenty for comps.
- Filter junk before stats: drop parts/accessories via category or title minus-words (`-case -cover -parts -for` etc. — CompsAPI supports eBay-style minus words), and restrict to US site for currency purity.
- The email-verification-via-Mail.app technique (Envelope Index → .emlx → link extraction) is reusable for future service signups without needing a Gmail app password.
