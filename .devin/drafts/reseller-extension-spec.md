# BargainHuntrs Reseller Extension — Product & Engineering Spec

**Status:** decision draft, spec only — no implementation  
**Date:** 2026-12-29  
**Question for owner:** go / no-go on a reseller-grade browser extension whose wedge is **retail-product-page → eBay-flip intelligence**.

## Executive verdict

**Conditional go.** The product concept is real and differentiated, but it is **not yet a build-first decision**. The make-or-break dependency is eBay sold-comp data. BargainHuntrs already has useful profit math, subscription billing, haul/BOLO data models, and reseller-adjacent infrastructure — but it does **not** currently have a reliable, scalable, production-grade sold-comps source. The correct sequence is:

1. **Validate sold-comp data supply first** (official Marketplace Insights application + third-party API bake-off), before building the full extension.
2. If comps are dependable at acceptable cost, build a **small Chrome MV3 MVP**: automatic overlay on Walmart/Target/Best Buy product pages, comps + net margin + confidence, editable comp query, save/track actions.
3. Launch only with an explicit distribution owner and weekly outreach motion. Do **not** assume Chrome Web Store + existing fleet traffic will create demand.

If either condition fails — no reliable comps, or no committed distribution motion — build the cheaper pure-web BOLO/matcher instead or do nothing.

---

## Codebase grounding — what exists today

This spec extends real infrastructure; it does not require a parallel product backend.

### Existing assets to reuse

- **FastAPI backend**: routers are mounted in `bargain-api/app/main.py`; production is `api.bargainhuntrs.com` on the Oracle/PM2 deployment described in repo ops docs.
- **JWT auth**: access tokens are 1 hour, refresh tokens 14 days, refresh sessions are server-side rows in `auth_sessions` (`bargain-api/app/routers/auth.py:60-61`, `239-272`; `bargain-api/app/db/models.py:9-27`). Login returns `accessToken`, `refreshToken`, `expiresIn`, and user payload (`auth.py:597-620`). Refresh currently reuses rather than rotates the refresh token (`auth.py:910-961`).
- **Passkeys/WebAuthn**: passkey registration/login endpoints exist under `/api/v1/auth/webauthn` (`bargain-api/app/routers/webauthn.py`). These must remain on `bargainhuntrs.com`; they cannot be invoked directly from a `chrome-extension://` origin as a relying-party equivalent.
- **Subscriptions/Stripe**: `/api/v1/subscriptions/create-checkout-session`, `/current`, `/cancel`, and webhook handling already exist (`bargain-api/app/routers/subscriptions.py`). Stripe service defines Free, Hunter `$9.99/mo`, Pro `$19/mo`, Agency `$49/mo`; Pro/Agency price IDs exist conceptually but checkout is deliberately disabled until differentiating features ship (`bargain-api/app/services/stripe_service.py:34-61`, especially `checkout_enabled: False`).
- **Profit math**: `calculate_profit()` already models eBay, Amazon FBA, StockX, Poshmark, and Mercari fees, shipping, tax, and return risk (`bargain-api/app/services/profit_calculator.py:136-241`). eBay final value fee/per-order fee assumptions already exist (`profit_calculator.py:74-77`).
- **Arbitrage engine shape**: `find_arbitrage_for_asin()` combines product price/history, eBay market price, and profit math (`bargain-api/app/services/arbitrage.py:202-287`). `/api/v1/arbitrage/scan` can scan an ASIN or bulk Amazon deals (`bargain-api/app/routers/arbitrage.py:1863-1956`) but is **not** suitable as the extension endpoint because it is Amazon-first, synchronous, mutation-heavy, and designed around deal ingestion.
- **Deal records**: `arbitrage_deals` already stores buy/sell prices, net profit, ROI, fee, BSR, retailer, niche, score, status (`bargain-api/app/db/models.py:291-324`).
- **Price snapshots**: `price_snapshots` exists for recorded price observations (`models.py:219-227`).
- **Haul tracking**: users can record bought/listed/sold inventory and realized/potential P&L through `/api/v1/dashboard/haul` (`bargain-api/app/routers/dashboard.py:218-325`).
- **BOLO list schema**: `user_list_items` supports `shopping|wishlist|bolo`, including `matched_deal_id`/`matched_at` (`models.py:718-739`) and CRUD endpoints (`dashboard.py:327-401`).
- **Resale pricing assistant**: `/api/v1/resale` tracks resale listings, caps free users at 10 listings, and computes repricing suggestions (`bargain-api/app/routers/resale.py:52-172`; `services/resale_pricing.py`).
- **Coupons/deals feed**: public/authenticated deal endpoints, coupons, affiliate links, and niche scanning already exist, but they are adjacent rather than core to the extension.

### Existing gaps / traps the spec must correct

- **The BOLO matcher is a schema promise, not an implemented product.** `UserListItem` comments say ingestion matches new deals against BOLO keywords (`models.py:719-723`), but there is no obvious matcher implementation in the codebase beyond CRUD. Treat this as a missing subsystem.
- **Current eBay sold-comp support is not production-real.**
  - `ebay_scraper.py` presents scraping as primary and Browse API as optional enhancement (`services/ebay_scraper.py:1-10`).
  - `_search_ebay_sold_api()` sends `soldItems:true` to the Browse API (`ebay_scraper.py:238-303`), but Browse API searches active listings; it does not provide sold/completed listings. This code path is based on a false premise and should not be trusted.
  - `get_ebay_market_price()` ultimately falls back to a static, hardcoded `CATALOG` of roughly two dozen Amazon ASINs (`ebay_scraper.py:341-388`; `services/product_catalog.py:35-106`). That is demo/reference data, not scalable comps.
  - `search_ebay_sold()` can scrape sold pages (`ebay_scraper.py:72-189`), but cloud scraping reliability/legality is explicitly caveated in the resale repricing service (`services/resale_pricing.py:20-24`).
- **Amazon/Keepa exists but is not the wedge.** `KEEPA_API_KEY` is configured as an optional env var (`core/config.py:149-150`) and `amazon_scraper.py` has a Keepa path plus HTML fallback. Useful for Amazon-side price history, but the proposed product is retail→eBay, not another Amazon FBA calculator.
- **CORS is explicit-origin only** (`core/config.py:34-42`; middleware in `main.py:33-40`). Do not solve extension access by adding a wildcard origin.

---

# 1. Product definition

## One-sentence product

**BargainHuntrs Lens**: a browser extension that, while a reseller is browsing a retail product page, overlays a compact decision panel showing what that item actually sells for on eBay, expected margin after fees/shipping, demand/velocity, and a transparent flip-confidence score.

Tagline alignment: **“Find it. Flip it. Profit.”** The extension is the “find it” moment at the exact point of sourcing.

## Core user experience

1. User browses a product detail page on Walmart, Target, Best Buy, etc.
2. Extension recognizes the product page and extracts only data already present in the user-rendered page:
   - retailer + URL
   - retailer item ID / SKU / TCIN
   - title, brand, model/MPN, UPC/GTIN when available
   - current price, sale/list price, availability, image, category hints
3. A branded side panel or floating card opens automatically (user can collapse it):
   - **eBay sold comps:** median, p25–p75 range, sold count, recency, sample sold listings
   - **demand:** sales/day and, when a defensible denominator exists, estimated sell-through; otherwise clearly label “velocity proxy”
   - **profit:** net profit, ROI, margin after platform fee, payment/per-order fee, estimated shipping, estimated tax, return-risk allowance
   - **deal score:** 0–100 with visible factor breakdown
   - **match confidence:** high/medium/low, never hidden behind a green score
   - editable comp query and one-click “wrong item?” correction
4. User actions:
   - save analysis
   - add to BOLO/watchlist
   - “I bought this” → create haul entry
   - copy optimized eBay search/listing title
   - open full analysis on bargainhuntrs.com
5. If comps are missing or the match is uncertain, say so plainly. Never fabricate confidence.

## Wedge versus SellerAmp / RevSeller / BuyBotPro

The incumbents are strong but structurally Amazon-first:

- SellerAmp answers “Can I sell this on Amazon, does it sell on Amazon, is it profitable after Amazon/FBA fees?” It supports RA/OA sourcing but its center of gravity is Amazon marketplace analysis. Pricing starts around `$19.95/mo`; extension/web/mobile bundle.
- RevSeller is an Amazon product-page calculator, roughly `$19.99/mo` or `$99.99/yr`.
- BuyBotPro is an Amazon confidence/deal analyzer, generally higher-priced.

**Our wedge is the reverse trade:**

> Retail arbitrage and eBay-flip first: “I am looking at Walmart/Target/Best Buy clearance — what will this realistically sell for on eBay/Mercari, and is it worth buying?”

Key differentiators:

1. **Automatic on retail pages**, not merely automatic on Amazon plus manual text-highlight elsewhere.
2. **eBay sold comps first**, not Amazon BSR/FBA fees first.
3. **BOLO + haul loop**: sourcing decision → watch/BOLO → bought/listed/sold P&L in one system.
4. **Retail-arbitrage audience language**: clearance, BOLO, flips, local sourcing, eBay comps — not FBA gating/Buy Box language.
5. **Transparent confidence** instead of pretending fuzzy product matching is exact.

This is differentiated, but not magically uncontested. SellerAmp can be used outside Amazon with extra clicks, and smaller eBay-comp tools exist. The wedge must be executed sharply: instant, retail-native, eBay-first.

## Explicit non-goals

- No cashback, coupon injection, checkout interception, or affiliate-link rewriting as the product thesis. That model was explicitly rejected.
- No Amazon-FBA-first clone of SellerAmp.
- No automated purchasing, cart manipulation, inventory botting, or bypassing retailer anti-bot controls.
- No “guaranteed profit” claims.
- No server-side mass scraping as the MVP foundation.

---

# 2. User stories with acceptance criteria

## P0 — smallest thing a flipper would plausibly pay for

### P0-1: Install and authenticate without friction

**As a reseller**, I can install the extension and connect it to my BargainHuntrs account in under two minutes.

Acceptance criteria:

- Chrome MV3 install opens a welcome screen with one primary “Connect account” action.
- Connect flow opens `bargainhuntrs.com` in a normal browser tab so password/passkey login happens on the correct web origin.
- After authorization, the extension becomes authenticated without the user copying/pasting a token.
- Extension shows account email, tier, and remaining comp-lookup quota.
- Logout revokes the extension refresh session server-side.
- Token is never exposed to content scripts or retailer pages.

### P0-2: Automatic product recognition on supported retail pages

**As a reseller**, when I open a Walmart/Target/Best Buy product page, the panel appears without me copying a URL or title.

Acceptance criteria:

- Supported PDP patterns are detected on initial load and SPA navigations.
- Extraction captures title + current price + URL in ≥90% of a 30-page test matrix (10 per retailer); captures at least one stronger identifier (retailer item ID, UPC/GTIN, MPN/model, or SKU) in ≥70%.
- No panel appears on cart, checkout, account, payment, or non-product pages.
- Panel renders within 500ms after extraction for cached analysis and shows a clear loading state otherwise.
- Unsupported/blocked pages fail closed with “unsupported or not enough product data,” not junk output.

### P0-3: eBay sold comps in-panel

**As a reseller**, I see what the item is actually selling for, not active-listing wish prices.

Acceptance criteria:

- Panel shows median sold price, p25/p75 range, sold count, lookback window, latest-sold recency, and up to 5 representative sample comps.
- Each sample comp displays title, sold price, sold date when available, condition, and outbound eBay link.
- If sold data is unavailable, panel says “No reliable sold comps” and does not substitute active asks without a prominent label.
- If only active listings exist, they are visually separated and labeled “asking prices — not sold comps.”
- Data source and cache age are visible (“updated 3h ago”).

### P0-4: Profit and ROI calculation with editable assumptions

**As a reseller**, I can see whether the item is worth buying after realistic costs.

Acceptance criteria:

- Uses existing backend `calculate_profit()` logic rather than duplicating fee math in JavaScript.
- Defaults: eBay selected; category generic unless confidently mapped; outbound shipping default visible; sales tax estimate visible.
- User can edit buy price, expected sell price, shipping, tax, and platform.
- Editing inputs recomputes net profit, ROI, margin, break-even sale price, and total costs without a page reload.
- Output includes fees as a line-item breakdown, not a single unexplained number.

### P0-5: Match confidence and correction loop

**As a reseller**, I can tell when the tool is unsure and fix the comp query.

Acceptance criteria:

- Every analysis returns `match_confidence` in `[0,1]` plus a human-readable reason (exact UPC, model match, title-only, weak title-only).
- Low-confidence matches cap the displayed deal score at 49 and show a warning color/state.
- User can edit the comp search query and rerun analysis.
- User correction is remembered for that product/account at minimum; global correction learning may be P1.
- Wrong-item feedback is recorded with product key, original query, corrected query, and confidence features.

### P0-6: Transparent deal score

**As a reseller**, I get a fast yes/no/maybe signal without being misled.

Acceptance criteria:

- Score is 0–100 and accompanied by at least four factor bars: profit/ROI, demand/velocity, match confidence, comp quality/sample size.
- Score formula is documented in a “How this score works” expandable explanation.
- No score is shown when there are zero sold comps; state becomes “insufficient data.”
- Score does not use hidden user-specific manipulation or engagement optimization.

### P0-7: Save, BOLO, and bought-state integration

**As a reseller**, I can turn an analysis into action inside BargainHuntrs.

Acceptance criteria:

- “Save” persists the analysis for the signed-in user.
- “Add BOLO” creates a `user_list_items` row with `list_type='bolo'` through existing dashboard list API or a thin extension wrapper.
- “I bought this” creates a dashboard haul row with title, URL, buy price, estimated sell price, estimated profit, and quantity.
- Duplicate clicks are idempotent or clearly update the existing entry.
- Web Hunter HQ reflects the created rows within one refresh.

### P0-8: Tier gating and quota enforcement

**As the business**, expensive comp lookups are controlled and monetized.

Acceptance criteria:

- Fresh comp lookups consume quota; cached analyses do not consume upstream provider cost.
- Quotas are enforced server-side, never only in the extension.
- Free users hitting quota see a clear upgrade prompt and can still view previously cached/saved analyses.
- API returns precise quota state: used, limit, reset timestamp.
- Extension cannot analyze while signed out beyond a small anonymous teaser (recommended: no anonymous comps in P0).

### P0-9: Failure honesty

**As a reseller**, I am never shown made-up precision.

Acceptance criteria:

- Provider outage produces a visible degraded state, not stale data presented as fresh.
- Stale cache is labeled with age.
- Low sample count (<3 sold comps) is labeled low confidence.
- All errors are actionable: retry, edit query, upgrade, or open support feedback.

## P1 — needed for retention and trust

1. **Analysis history** — searchable list of recently analyzed products on web. Acceptance: extension save appears in web history with retailer, title, price, score, profit, timestamp.
2. **Real BOLO matcher** — ingestion pipeline matches active deals to BOLO titles/target prices and alerts users. Acceptance: creating a BOLO item, then inserting/scraping a matching active deal, sets `matched_deal_id` and creates one deduped notification.
3. **Comp refresh control** — paid user can force refresh within quota. Acceptance: response shows new `fetched_at` or explains negative cache.
4. **Retailer expansion** — Home Depot, Lowe’s, Kohl’s, Costco/Sam’s where extraction is feasible. Acceptance: same extraction matrix targets as P0.
5. **User cost defaults** — shipping, tax, platform, target ROI saved server-side. Acceptance: defaults apply across extension and web.
6. **Onboarding checklist** — connect account, analyze first product, correct a query, create first haul. Acceptance: completion tracked without invasive analytics.
7. **Deal-quality explanations** — “why this score” includes concrete factors such as 18 sold/30d, median $86, ROI 42%.

## P2 — expansion after evidence

1. Firefox Add-ons release.
2. Amazon PDP support as a secondary surface, explicitly not the wedge.
3. Mercari/Facebook Marketplace pricing hints if legal, reliable data sources exist.
4. Local inventory/store pickup hints where official APIs/terms permit.
5. Export to Google Sheets/CSV.
6. Shared team workspaces / agency tier.
7. Community validation (“3 hunters analyzed this today”) with strict privacy thresholds.
8. Mobile barcode scan deep integration with the same analysis backend.
9. Optional shareable flip-score screenshots for organic distribution, subject to owner media review before external use.

---

# 3. Architecture

## High-level shape

```
Retail PDP in user's browser
  └─ content script (read-only extraction from rendered page)
       └─ extension UI in Shadow DOM
            └─ chrome.runtime messages
                 └─ MV3 service worker (auth + API client + cache coordination)
                      └─ https://api.bargainhuntrs.com
                           ├─ extension auth/pairing router
                           ├─ extension analysis router (new)
                           ├─ existing dashboard haul/list APIs
                           ├─ existing subscriptions APIs
                           ├─ profit calculator service
                           ├─ product matching + comp cache (new)
                           └─ external comp/provider integrations
```

## Browser support

- **Chrome first**: largest reseller/extension market and fastest validation.
- **Firefox second**: only after Chrome activation metrics prove value. Design cross-browser from day one but do not pay the double-store QA cost in P0.
- Edge can often install Chrome extensions; do not explicitly support/test it in P0.

## Extension package

Recommended implementation shape (not yet built):

- `bargain-extension/` in the monorepo.
- TypeScript.
- Small UI library or carefully bundled Preact/React subset; no remote code.
- Build with a modern extension-oriented toolchain (WXT or equivalent) if it reduces MV3/Firefox divergence; otherwise plain esbuild + static manifest is acceptable.
- pnpm only.
- Branded visual design — dark, high-contrast, information-dense but polished. No default-white programmer panel. Owner reviews screenshots before any store or marketing use.

## Manifest V3 permission model

P0 manifest should be narrow:

```json
{
  "manifest_version": 3,
  "permissions": ["storage"],
  "host_permissions": [
    "https://api.bargainhuntrs.com/*",
    "https://www.walmart.com/*",
    "https://www.target.com/*",
    "https://www.bestbuy.com/*"
  ],
  "content_scripts": [
    {
      "matches": [
        "https://www.walmart.com/*",
        "https://www.target.com/*",
        "https://www.bestbuy.com/*"
      ],
      "run_at": "document_idle"
    }
  ]
}
```

Notes:

- Product-detail path matching is enforced inside the content script because retailer URL patterns are complex and SPA-like.
- Do **not** request `<all_urls>`, `tabs`, `cookies`, `webRequest`, `history`, or broad host permissions in P0.
- `identity` is optional depending on final pairing implementation; avoid if the normal-tab pairing flow is sufficient.
- `notifications` and `alarms` are P1 only if needed for background refresh.
- Host permissions expand only when a retailer adapter actually ships.

## Content-script responsibilities

Content scripts should be intentionally dumb:

1. Detect PDP state using retailer-specific adapters.
2. Extract product facts already present in DOM, JSON-LD, meta tags, or page state.
3. Render the Shadow DOM panel.
4. Send structured messages to the service worker.
5. Never store tokens.
6. Never directly call `api.bargainhuntrs.com` (avoid page-origin CORS and token leakage).
7. Never scrape additional retailer pages or issue background requests to retailer domains.
8. Sanitize every extracted string before rendering; treat page content as hostile input.

Retailer adapters:

```ts
interface ExtractedProduct {
  retailer: 'walmart' | 'target' | 'best_buy';
  canonicalUrl: string;
  retailerItemId?: string;
  upc?: string;
  gtin?: string;
  mpn?: string;
  model?: string;
  brand?: string;
  title: string;
  price?: number;
  listPrice?: number;
  currency: 'USD';
  imageUrl?: string;
  categoryHints: string[];
  extractionConfidence: number;
  extractorVersion: string;
}
```

Every adapter carries a version so backend cache invalidation and bug diagnosis can correlate extraction changes.

## Service worker responsibilities

The MV3 service worker is the trusted extension boundary:

- Holds access token in memory/`chrome.storage.session` where supported.
- Holds refresh token in extension storage; content scripts cannot access it.
- Performs all API calls.
- Refreshes tokens before expiry.
- Enforces local debouncing (same canonical product not re-sent within N minutes unless force refresh).
- Receives extraction messages, validates shape, and posts analysis requests.
- Maintains a small local LRU cache for instant repeat views.
- Emits no data to retailer pages beyond rendering the user-facing panel.

## Backend endpoints — reuse vs new

### Reuse as-is or with minimal wrappers

| Capability | Existing endpoint/service | Use in extension |
|---|---|---|
| Current account/tier | `GET /api/v1/auth/me`, `GET /api/v1/subscriptions/current` | account state, tier display |
| Stripe checkout | `POST /api/v1/subscriptions/create-checkout-session` | upgrade flow opens returned Stripe URL in browser tab |
| Haul creation | `POST /api/v1/dashboard/haul` | “I bought this” |
| BOLO/list creation | `POST /api/v1/dashboard/lists` | “Add BOLO” |
| Profit math | `services/profit_calculator.calculate_profit()` | server-side margin calculation |
| Rate limiting | `app.core.rate_limit.rate_limit_or_429` | extension quota buckets |

### Do **not** use as the core endpoint

`POST /api/v1/arbitrage/scan` is unsuitable because it:

- assumes Amazon/ASIN-first input,
- performs long synchronous scans,
- writes scan runs and deal rows as side effects,
- does not accept normalized retailer product extraction,
- lacks cache-first semantics and per-extension quota accounting.

### New endpoints

#### Extension auth pairing

```
POST /api/v1/auth/extension/pair
Authorization: Bearer <normal web access token>
Body: { "pairing_token": "<128-bit random>", "device_label": "Chrome on Mac" }
→ 201 { "expires_in": 300 }
```

Called by the first-party `/extension/connect` web page after the user signs in normally. Stores only a hash of `pairing_token`.

```
POST /api/v1/auth/extension/pair/claim
No auth
Body: { "pairing_token": "<128-bit random>" }
→ 200 {
  "accessToken": "...",
  "refreshToken": "...",
  "expiresIn": 3600,
  "user": {...},
  "scope": "extension"
}
```

Single-use, short-lived, heavily rate-limited. Extension polls this after opening the connect page. Tokens are returned directly to the extension, never rendered into the web page.

```
POST /api/v1/auth/extension/refresh
Body: { "token": "<extension refresh token>" }
→ 200 { "accessToken", "refreshToken", "expiresIn" }
```

Rotates refresh tokens atomically. Reuse of an old refresh token revokes the whole extension session. Existing `/auth/refresh` intentionally remains untouched for web/mobile compatibility.

Required schema evolution:

- `auth_sessions.client_type` (`web|mobile|extension|unknown`)
- `auth_sessions.device_label`
- `auth_sessions.scope` or equivalent metadata
- optional `auth_sessions.rotated_from_id` / generation counter

Because existing access JWTs contain only `sub` and `exp` (`auth.py:239-242`), extension tokens should carry `client='extension'` and a limited scope claim. Backend authorization needs an explicit allowlist so an extension token cannot call sensitive account-deletion/password/session-management endpoints. Do not silently mint full-account bearer tokens for a high-churn browser surface.

#### Analysis

```
POST /api/v1/extension/analyze
Authorization: Bearer <extension access token>
Body: {
  "product": ExtractedProduct,
  "preferences": {
    "sell_platform": "ebay",
    "shipping_out": 5.99,
    "tax_rate": 0.08,
    "force_refresh": false,
    "custom_query": null
  },
  "client_analysis_id": "<uuid>"
}
→ 200/202 {
  "analysis_id": "...",
  "status": "ready|pending",
  "cache": { "state": "hit|miss|stale|negative", "age_seconds": 123 },
  "product_key": "walmart:item:123456",
  "match": {
    "confidence": 0.91,
    "method": "upc_exact|mpn_exact|model_strong|title_fuzzy",
    "query_used": "...",
    "explanation": "..."
  },
  "comps": {
    "source": "marketplace_insights|third_party|scrape_fallback|none",
    "lookback_days": 90,
    "sold_count": 37,
    "sold_count_30d": 14,
    "sales_per_day_30d": 0.47,
    "sell_through_estimate": null,
    "median": 86.00,
    "p25": 72.00,
    "p75": 101.00,
    "min": 59.99,
    "max": 129.00,
    "latest_sold_at": "...",
    "samples": [...]
  },
  "profit": {
    "buy_price": 39.00,
    "sell_price": 86.00,
    "platform_fee": 11.40,
    "shipping_out": 5.99,
    "tax": 3.12,
    "return_risk_cost": 3.44,
    "total_costs": 62.95,
    "net_profit": 23.05,
    "roi": 0.591,
    "margin": 0.268,
    "break_even_sale_price": 62.95
  },
  "deal_score": {
    "score": 78,
    "cap_reason": null,
    "factors": {...}
  },
  "quota": { "used": 17, "limit": 300, "reset_at": "..." }
}
```

```
GET /api/v1/extension/analyze/{analysis_id}
```

Poll pending jobs. Cache hits may return `ready` directly from POST.

```
POST /api/v1/extension/analyze/{analysis_id}/correct-query
Body: { "query": "KitchenAid KSM150PSER Artisan mixer" }
```

Records correction, reruns or queues analysis, and stores correction mapping.

```
GET /api/v1/extension/history
POST /api/v1/extension/analyze/{analysis_id}/save
```

Can be thin wrappers over user-owned records; do not duplicate haul/list semantics.

## Product matching pipeline

This is the technical heart of the product.

1. **Canonical retailer identity**
   - Walmart item ID from URL/page state.
   - Target TCIN.
   - Best Buy SKU.
   - UPC/GTIN when present.
   - brand + MPN/model when present.
2. **Normalize title**
   - lowercase, strip retailer noise, size/color/pack descriptors into structured attributes where possible.
   - preserve exact model numbers and alphanumeric tokens.
3. **Candidate comp queries**
   - exact UPC/GTIN query if supported by provider
   - brand + MPN/model
   - brand + strongest noun phrase
   - raw cleaned title fallback
4. **Comp filtering**
   - condition match, preferably New.
   - exclude lots/bundles unless retail item is a bundle.
   - exclude parts, accessories, “for parts,” broken, empty box, manual-only.
   - remove extreme outliers via IQR or robust z-score.
   - require minimum token/model overlap for high confidence.
5. **Statistics**
   - median, p25/p75, min/max, count, latest sold date.
   - velocity = sold count / days in window.
   - true sell-through only if both sold and active supply denominator are available; otherwise display “velocity,” not sell-through.
6. **Confidence**
   - UPC exact: 0.9+
   - MPN/model exact: 0.75–0.9
   - strong title with brand/model: 0.55–0.75
   - title-only fuzzy: <0.55
   - low sample count or high variance lowers confidence further.

The user must be able to override. Fully automated correctness is not realistic in P0.

## Deal score

Recommended initial transparent formula:

```
base =
  35% profit/ROI strength
+ 25% demand velocity
+ 20% match confidence
+ 10% comp sample quality
+ 10% price stability / low variance
```

Rules:

- cap score at 49 when match confidence <0.55;
- cap at 59 when sold sample count <3;
- no score when sold count = 0;
- display component breakdown, not just final score;
- score is decision support, not a guarantee.

## Caching strategy — comps are expensive

Caching is architectural, not an optimization.

### Cache layers

1. **Extension local LRU** — minutes to hours; instant repeat panel rendering.
2. **Backend product identity cache** — retailer product facts, 30 days or until extraction version changes.
3. **Backend comp snapshot cache** — user-independent aggregate stats + representative samples.
4. **Negative cache** — remember “no comps” briefly so repeated misses do not burn quota.
5. **User analysis cache** — stores user-specific inputs/results but recomputes cheap math as needed.

### Proposed TTLs

- Hot/high-velocity items: 6 hours.
- Normal items: 12–24 hours.
- Low-volume stable items: 48–72 hours.
- Negative/no-match: 2–6 hours.
- Product identity normalization: 30 days.
- User correction: permanent unless explicitly invalidated.

Stale-while-revalidate is allowed, but stale data must display age. Force refresh consumes quota.

### Possible tables

```
extension_products
  product_key PK
  retailer, retailer_item_id, upc, gtin, mpn, model, brand,
  title, normalized_title, category_hints jsonb,
  first_seen_at, last_seen_at, extractor_versions jsonb

comp_snapshots
  id uuid PK
  marketplace text
  query_hash text unique-ish
  query_text text
  source text
  stats jsonb             -- median/p25/p75/count/velocity/etc.
  sample_comps jsonb      -- minimal normalized facts needed for display
  fetched_at, expires_at, negative boolean

product_comp_links
  product_key, comp_snapshot_id,
  match_method, match_confidence, features jsonb,
  corrected_by_user_id nullable, created_at

extension_analyses
  id uuid PK
  user_id FK
  product_key
  input jsonb
  result jsonb
  status, created_at

extension_usage_counters
  user_id, period_start, fresh_lookups, force_refreshes
```

Store normalized facts needed to render product/comps. Do not warehouse full scraped HTML or unnecessary user browsing data.

## Rate limits and abuse controls

- Pairing claim: strict per-IP and per-token limits, single use, 5-minute expiry.
- Analyze: per-user monthly fresh-lookup quota + short-term burst cap (for example 10/minute).
- Force refresh: separate smaller quota.
- Concurrent analysis jobs per user: 3.
- Global provider-budget circuit breaker: when upstream daily/monthly spend crosses a threshold, serve cache-only and surface degraded state.
- Cache hits are unlimited or nearly unlimited; fresh upstream lookups are the scarce resource.
- All limits server-side. Extension display is advisory.

Initial quota proposal, subject to vendor unit economics:

| Tier | Fresh comp lookups / month | Force refreshes / month | Notes |
|---|---:|---:|---|
| Free | 25 | 0 | enough to evaluate, not enough to operate |
| Hunter `$9.99` | 300 | 30 | casual flipper |
| Pro `$19` | 1,000 | 100 | reseller-grade individual |
| Agency later | custom/pooled | custom | only after team demand exists |

These are launch levers, not sacred constants. If upstream comp cost is high, lower them before sacrificing margin.

## Security architecture

- No remote code in extension; all logic bundled and reviewable.
- Content-script UI uses Shadow DOM but still treats extracted page data as untrusted.
- All strings rendered as text nodes or framework-escaped values; no `innerHTML`.
- Tokens never enter content scripts.
- Access token lifetime remains 1 hour.
- Extension refresh tokens rotate and are revocable.
- Extension tokens are scoped; sensitive account endpoints reject them.
- Analyze payloads are schema-validated and size-limited.
- Retailer URLs canonicalized server-side to strip user-specific tracking parameters unless needed for identity.
- No browsing history endpoint. Backend receives product-page context only when the extension analyzes a supported PDP.

## CORS reality

Do not rely on `chrome-extension://` wildcard CORS. In MV3, cross-origin requests should be made from the service worker with explicit host permission. Content-script fetches would inherit page/CORS complications and are prohibited by this design. If Firefox/Chromium implementation details still require CORS, add exact stable extension origins to backend configuration after store IDs are known — never `*` with credentials.

---

# 4. Data sourcing reality check — brutally honest

This is the make-or-break section.

## eBay sold comps

### Official APIs

| Source | Reality | Product implication |
|---|---|---|
| eBay Browse API | Active listings/search inventory. It does **not** provide sold/completed listings. | Useful for active asking-price context only; insufficient for core product. |
| eBay Finding API `findCompletedItems` | Entire Finding API decommissioned 2025-02-04. | Dead. Do not build against it. |
| eBay Marketplace Insights API | Official sold-history API (`item_sales/search`) with up to ~90-day sales history. Limited Release, restricted to approved developers; current third-party documentation indicates it is not open to ordinary new users. | Best possible data if approved, but approval cannot be assumed. Apply immediately; treat as upside, not MVP dependency. |
| Terapeak / Seller Hub | Real eBay research data but manual product research interface, not a licensed automation API. | Not a backend data source. |

Important correction to current code assumptions: `EBAY_CLIENT_ID`/`EBAY_CLIENT_SECRET` may enable Browse API access, but that does **not** mean sold comps are available. The existing `soldItems:true` Browse API path is not a valid foundation.

### Scraping eBay sold pages

The existing scraper parses eBay sold/completed search HTML. That proves technical feasibility, not business viability.

Reality:

- eBay’s user agreement historically prohibits automated copying/monitoring without permission.
- eBay has previously litigated automated access (`eBay v. Bidder's Edge`).
- Modern CFAA risk for purely public pages is less clear after hiQ/van Buren, but reduced CFAA risk does **not** eliminate breach-of-contract, trespass-to-chattels, copyright/database, state-law, or account/IP-block exposure.
- Cloud/datacenter scraping is brittle and eBay can block or degrade it at any time.
- Using rotating proxies/anti-bot evasion increases both operational cost and the appearance of intentional circumvention.

Therefore:

- **Do not make server-side eBay scraping the primary paid-product dependency.**
- It may be a clearly labeled fallback in small volume while validating demand, but only after owner accepts ToS/legal risk.
- Do not represent scraped output as official eBay data.

### Third-party sold-comps APIs

Multiple vendors now sell eBay sold-comps APIs because the official API is restricted. Examples in current search results include SoldComps/CompsAPI-style services.

Advantages:

- no eBay approval gate;
- structured sold prices, dates, stats, sometimes condition/shipping;
- fast enough for a cache-first extension;
- some offer free/low-volume evaluation tiers.

Risks:

- many are likely scraping eBay themselves; legal and continuity risk is outsourced, not eliminated;
- data quality varies materially, especially accepted Best Offer prices, multi-quantity listings, variants, bundles, and exact product matching;
- vendor pricing can make heavy reseller usage uneconomic;
- small vendors can disappear or change terms.

**P0 validation requirement:** run a bake-off on at least 100 real retail products across electronics, toys, tools, kitchen, shoes/apparel, and home. Score each vendor for:

- exact-match rate using UPC/MPN/model;
- sold count freshness and date coverage;
- price distribution sanity;
- sample-comp usefulness;
- latency;
- cost per fresh lookup at 300/1,000/5,000 lookups per month;
- contractual permission to display derived stats and sample links to end users.

If no vendor passes, the extension should not ship as a paid product.

## Sell-through truth

“Sell-through” is often abused in reseller tools.

- Sales/day can be computed from sold dates.
- True sell-through needs supply/denominator data: sold count versus active/ended inventory over a period.
- Browse API can potentially provide active listing counts but not a perfect historical denominator.
- Third-party sold data may not include unsold/completed listings.

Therefore P0 should display:

- `sold_count_30d`
- `sales_per_day_30d`
- `latest_sold_at`

Only display “sell-through %” when numerator and denominator are defensible; otherwise call it **velocity proxy**. Precision theater destroys trust.

## Amazon data

- Amazon PA-API 5.0 is being deprecated in favor of Creators API (public documentation says PA-API deprecation April 30, 2026), and request rates are tied to affiliate performance.
- Keepa is already integrated optionally in the codebase. Keepa pricing is meaningful: public plans start around €49/month for 20 tokens/minute, with roughly 1 token per basic product request; heavier offer data costs more.
- The extension does **not** need server-side Amazon product lookups in P0 if Amazon is not a P0 surface. It should read the retail page the user already loaded.
- If Amazon support is later added, Keepa can provide price/BSR history, but that pushes us toward the crowded SellerAmp game and should be deliberately secondary.

## Retailer product data

Client-side extraction is the right P0 architecture because the user’s browser already rendered the page. It avoids most incremental automated traffic.

Official retailer APIs are not a clean replacement:

- Walmart affiliate API offers item price/availability/search, but Walmart terms restrict use to affiliate advertising purposes, impose rate limits, and explicitly restrict competitive price-analysis use. Using it to power arbitrage intelligence is legally/contractually questionable.
- Target partner datafeed/API terms are restrictive; API/content use requires permission and prohibited uses include redistribution to third-party marketplaces.
- Best Buy has public product APIs historically, but current access/terms and commercial reuse rights must be reviewed before relying on them.

Thus:

- use official retailer APIs only if written permission/terms clearly permit the exact use;
- do not server-scrape retail sites at scale for the MVP;
- accept that retailer DOM adapters will break and require maintenance.

## Data-source decision gate

Before Phase 1 build, answer these with evidence:

1. Did eBay approve Marketplace Insights? yes/no/pending.
2. Which third-party sold-comp vendor passed the 100-product bake-off?
3. Fully loaded cost per fresh comp lookup at target usage?
4. Can we display stats/samples under vendor terms?
5. What is fallback behavior if vendor disappears?

Go only if answers produce a credible gross margin and legal posture.

---

# 5. Monetization & gating

## Model

Subscription SaaS only. No cashback float, no affiliate-network volume dependency, no checkout coupon hijack.

Existing affiliate monetization in the BargainHuntrs deal feed can continue independently, but the extension must not rewrite retailer links or inject affiliate redirects as its core value. That would muddy the reseller trust proposition and recreate the consumer-coupon model the owner rejected.

## Packaging recommendation

Use existing Stripe/subscription infrastructure; do not build extension-specific billing.

- **Free** — evaluate the overlay; limited fresh comp lookups.
- **Hunter `$9.99/mo`** — casual reseller usage.
- **Pro `$19/mo`** — the real reseller-grade tier and first meaningful feature justification for enabling existing-but-disabled Pro checkout.
- **Agency `$49/mo`** — defer until team/shared-usage features exist.

This maps cleanly to `SUBSCRIPTION_PLANS` already present in `stripe_service.py`. Enabling Pro requires:

1. real Pro-only functionality (this extension can be that functionality),
2. Stripe price ID configured,
3. `checkout_enabled` flipped only after QA,
4. web pricing page updated in the same release.

## Feature gates

Recommended:

| Feature | Free | Hunter | Pro |
|---|---|---|---|
| Install + connect | yes | yes | yes |
| Cached/saved analyses | yes | yes | yes |
| Fresh comp lookups | 25/mo | 300/mo | 1,000/mo |
| Full sample comps | first 1–2 blurred/limited | yes | yes |
| Force refresh | no | limited | higher |
| Editable comp query | limited reruns | yes | yes |
| BOLO integration | yes, low cap | yes | yes |
| Haul integration | yes | yes | yes |
| Analysis history | 7 days | 90 days | unlimited-ish / 1 year |
| Multi-platform profit settings | eBay only | eBay + Mercari/Poshmark | all supported platforms |
| Priority queue | no | no | yes |

Blurring should be used carefully: enough to prove value, not so little that free users cannot evaluate accuracy.

## Upgrade UX

- Quota exhaustion opens a plan comparison on `bargainhuntrs.com/pricing` or invokes existing checkout-session endpoint and opens Stripe in a normal tab.
- Extension displays current tier but never handles card data.
- Stripe webhook remains authoritative for entitlement.
- Past-due behavior follows existing subscription logic; do not invent separate extension billing state.

## Unit economics guardrail

Before setting final quotas, calculate:

```
monthly upstream comp cost per user
= fresh lookups/user/month × vendor cost/lookup
+ expected support/infra cost
```

Target gross margin should be ≥80% before support. If a `$9.99` user can burn >$3 of upstream data monthly, Hunter is underpriced or quotas are too generous.

---

# 6. Distribution plan — zero-budget realistic

## Hard truth

The portfolio’s proven bottleneck is distribution: roughly ~2 signups/month per property is the observed pattern when products rely on passive presence. This extension will repeat that pattern if the plan is “publish to Chrome Web Store and post a few links.”

The distribution advantage must be manufactured deliberately.

## Why an extension has a real distribution surface

Unlike a web-only tool, the extension can appear at the exact high-intent moment: while a flipper is already sourcing on a retail site. Chrome Web Store search also captures bottom-of-funnel queries. But that only works if the listing is optimized and initial ratings/users create credibility.

## Chrome Web Store SEO positioning

Use narrow reseller language, not generic coupon language.

Candidate title:

**BargainHuntrs Lens — eBay Sold Comps for Flipping**

Long-tail keyword themes for description/subtitle/screenshots:

- eBay sold comps
- retail arbitrage tool
- online arbitrage sourcing
- flipping items for profit
- reseller profit calculator
- eBay flipping tool
- BOLO list / be on the lookout
- Walmart clearance flipping
- Target clearance flipping
- Best Buy open box / clearance sourcing
- resale margin calculator
- sell on eBay profit estimator

Compliance notes:

- do not stuff competitor names;
- use “for eBay” carefully and include independence disclaimer;
- screenshots must be polished and truthful, not mock precision;
- no “guaranteed profit” language.

## Launch sequence

### Phase A — private proof (weeks -3 to -1)

1. Recruit 10–20 active flippers, not friends:
   - r/Flipping participants where self-promotion rules permit,
   - reseller Discord servers,
   - YouTube commenters/micro-community members,
   - existing BargainHuntrs email users who identify as resellers.
2. Offer free Pro for 60–90 days in exchange for structured feedback.
3. Require each beta tester to analyze at least 20 real products and report wrong matches.
4. Instrument activation:
   - install → connect rate;
   - connect → first successful analysis;
   - first analysis → second session;
   - correction rate;
   - paid-intent interviews.
5. Collect 3 permissioned testimonials/screenshots only after owner reviews them.

### Phase B — public Chrome launch (week 0)

1. Chrome Web Store listing with 4–6 strong screenshots and one short video.
2. Add extension CTAs to existing high-intent BargainHuntrs guides:
   - retail arbitrage beginner guide,
   - how resellers find deep discounts,
   - best things to flip,
   - clearance-tag guide.
3. Post useful educational content, not naked promotion:
   - “How to read eBay sold comps without getting fooled by asking prices”
   - “Why a 40% retail discount can still be a bad flip”
   - “5 BOLO mistakes that make resellers buy junk”
4. Use X/Instagram/TikTok demo clips showing a real product and real uncertainty/correction, not fake green profit porn. External posts require owner approval per portfolio rule.

### Phase C — creator/community motion (weeks 1–6)

1. Build a list of 30–50 micro flipper YouTube channels (roughly 1k–100k subs) and Discord/community owners.
2. Personalized outreach only:
   - mention one specific video/thread;
   - offer free Pro for them + a small number of audience beta codes;
   - ask for harsh feedback first, sponsorship later.
3. Do not mass-spam links. One useful demo video asset they can react to is enough.
4. Participate in r/Flipping as a useful account. Follow subreddit self-promotion rules; use weekly threads where appropriate.
5. Publish weekly “comp autopsy” posts showing bad matches and fixes — this builds trust in a fuzzy-data product.

### Success gates

After 30 days public launch:

- ≥100 installs,
- ≥40 connected accounts,
- ≥20 weekly active analyzers,
- ≥30% week-2 retention among users who complete one analysis,
- ≥5 paying users or strong written purchase intent from at least 15 qualified beta users,
- correction rate trending down after matching fixes,
- upstream comp cost per active paid user sustainable.

If these are not met, stop expanding and reassess before Firefox/retailer expansion.

---

# 7. Compliance & legal

## Chrome Web Store requirements

- Privacy policy URL required.
- Privacy practices form must accurately disclose:
  - authentication identity/email,
  - product-page URL/title/price/identifiers sent to backend for supported retailer pages,
  - analysis history,
  - subscription/tier status,
  - diagnostics/quota usage.
- Declare and justify every permission.
- Single purpose: product research/profit analysis for supported retail product pages.
- No remote code execution. All logic must be bundled in the submitted package.
- Do not request permissions for future features.

## Data minimization commitments

Recommended commitments, assuming implementation honors them:

- We do not collect general browsing history.
- We do not read cart, checkout, payment, or account pages.
- We process supported product-page context only to provide the requested analysis.
- We do not sell user browsing data or personal information.
- We do not use retailer page content for advertising profiles.
- Users can delete analysis history/account through existing account/privacy flows.

Do not make broader promises than implementation supports. If diagnostics/analytics are added, disclose them.

## Permissions minimization

P0 only:

- `storage` for auth/session/preferences/local cache.
- explicit retailer host permissions.
- API host permission.

Avoid:

- `<all_urls>`
- `tabs`
- `cookies`
- `history`
- `webRequest`
- broad optional host permissions “just in case”

## Scraping / data-use legal posture

Not legal advice; owner should get counsel before paid scale if scraping remains in the supply chain.

- Public accessibility does not mean unrestricted reuse.
- eBay and retailers often prohibit automated copying in ToS/robots directives.
- hiQ reduced some CFAA certainty around public pages, but contract and other theories remain.
- Client-side rendering/extraction is materially lower risk because the user is viewing pages in their own browser and the extension is assistive software; it is not a server-side crawler.
- Do not bypass CAPTCHAs, bot walls, rate limits, or access controls.
- Do not use rotating proxies as a product foundation.
- Respect source attribution/link-out requirements where applicable.
- Third-party API terms must permit display of derived data to end users.

## Consumer-protection / financial claims

- Label outputs as estimates.
- Show assumptions.
- No guarantee of sale price, sell-through, profit, or investment return.
- Fees and shipping change; users must verify before purchase/listing.
- Keep tax/return-risk estimates visibly configurable.

## Trademark/platform disclaimers

Use nominative references carefully:

“BargainHuntrs is not affiliated with, endorsed by, or sponsored by eBay, Walmart, Target, Best Buy, or other referenced retailers/marketplaces.”

Do not use logos in ways implying endorsement.

---

# 8. Phased build plan & effort sizing

Assumes one strong full-stack engineer plus owner review. Calendar estimates are not commitments if data validation fails.

## Phase 0 — data and demand validation gate (3–7 working days)

Deliverables:

- Marketplace Insights access application submitted/documented.
- 100-product third-party comp bake-off spreadsheet.
- Retail extraction feasibility matrix for 30 Walmart/Target/Best Buy PDPs manually inspected.
- Quota/unit-cost model.
- 10–20 beta-user outreach list prepared.
- Go/no-go memo.

Effort: **0.5–1 week**.

Exit criteria:

- at least one comps source meets quality/cost/terms threshold;
- extraction is feasible on target retailers;
- owner explicitly approves legal/data posture.

## Phase 1 — Chrome overlay MVP (3–5 weeks)

Workstreams:

1. Extension scaffold + branded panel (3–5 days)
2. Retail adapters + SPA detection + extraction test matrix (4–6 days)
3. Pairing auth + scoped/rotating extension sessions (3–4 days)
4. Analysis endpoint, async job flow, quota/rate limiting (4–6 days)
5. Product normalization/matching/confidence + correction loop (5–8 days)
6. Comp provider integration + cache tables/TTL/negative cache (4–6 days)
7. Profit math integration + editable assumptions (2–3 days)
8. Save/BOLO/haul wiring (2–3 days)
9. Tests, telemetry-light diagnostics, QA hardening (3–5 days)
10. Chrome Web Store listing assets/review submission (2–4 days)

Effort: **4–6 engineer-weeks** depending on matching complexity and auth scope changes.

MVP acceptance release candidate:

- 30-page extraction matrix passing P0 thresholds;
- 50-product comp accuracy review;
- cache hit latency <500ms server time, fresh analysis usually <5s or cleanly pending;
- no secrets/tokens in content scripts;
- quota bypass impossible from client;
- owner-approved visual design and screenshots.

## Phase 2 — retention loop + BOLO matcher (2–4 weeks)

- implement actual ingestion-time BOLO matcher;
- notifications/alerts for matches;
- web analysis history;
- user cost defaults;
- force refresh;
- improved correction learning;
- comp quality dashboards;
- retailer expansion to Home Depot/Lowe’s/Kohl’s if justified.

## Phase 3 — distribution-led iteration (ongoing 4–6 weeks)

- beta cohort feedback fixes;
- creator outreach;
- SEO landing pages;
- pricing/quota experiments;
- Chrome rating/review flywheel.

## Phase 4 — Firefox + platform expansion (2–3 weeks)

Only after Chrome success gates:

- Firefox packaging/QA;
- Amazon secondary surface;
- potential Mercari/Poshmark data exploration;
- mobile deep links/barcode scan.

## What is deliberately not in MVP

- full BOLO alerting automation,
- retailer inventory checking,
- Amazon FBA eligibility/gating,
- team workspaces,
- broad retailer coverage,
- AI-generated listing copy,
- cashback/coupons.

---

# 9. Risks & honest cons

## 1. eBay sold data may simply be unavailable at viable cost

This is existential. The official API is restricted; the old Finding API is dead; scraping is brittle/risky; third-party vendors are unproven. If comps are wrong or expensive, the product has no core.

## 2. Existing BargainHuntrs comp infrastructure is weaker than it appears

The code has the right nouns — eBay scraper, market price, arbitrage — but the current production fallback is a small hardcoded catalog and the Browse API path misunderstands sold-data availability. This must be fixed honestly rather than papered over in marketing.

## 3. Product matching is brutally hard

Retail titles are inconsistent. Variants, bundles, sizes, colors, model numbers, refurb/open-box condition, and marketplace inventory all create false matches. A confident wrong answer is worse than no answer. Correction UX and confidence caps are mandatory.

## 4. Retailer DOM adapters are maintenance obligations

Walmart/Target/Best Buy change markup frequently. SPA rendering, bot interstitials, regional variants, and A/B tests will break extraction. This is ongoing operational cost.

## 5. Legal/ToS exposure never reaches zero

Client-side extraction is lower risk, but third-party comp vendors and any scraping fallback carry contractual/legal ambiguity. Owner must accept that explicitly.

## 6. Data cost can invert SaaS economics

A flipper may analyze hundreds of products weekly. If every lookup costs real money, low-price subscriptions can lose money. Quotas and caching must be conservative until measured.

## 7. Incumbents can copy the positioning

SellerAmp already has sourcing infrastructure, user base, and Amazon data. Its weakness is structural focus, not incompetence. If eBay data becomes accessible, incumbents can add it. The moat would then be workflow/community/distribution, not the panel alone.

## 8. Chrome Web Store review and permission scrutiny

Broad permissions cause rejection or user distrust. Even narrow host permissions require clear justification. Retail/product data transmission must match privacy disclosures exactly.

## 9. Extension auth increases account-security blast radius

Browser extensions are high-value malware targets. Weak token handling would expose full BargainHuntrs accounts. Scoped rotating sessions are necessary, adding backend complexity.

## 10. Distribution may fail again

This is the portfolio-pattern risk. An excellent extension can still die at ~2 signups/month if launch relies on passive SEO/fleet cross-promo. The product is only rational if there is a committed channel motion: beta flippers, creator outreach, community participation, and measurable weekly iteration.

## What must be true for this not to repeat the fleet distribution pattern

Plainly:

1. At least 10 real flippers must commit to beta use before public launch.
2. At least 3 creator/community distribution partners must agree to look at or share the beta.
3. Chrome Web Store listing must target high-intent reseller search terms with credible screenshots/reviews.
4. Owner or an accountable agent must run outreach every week for at least 6 weeks.
5. Activation metrics must be reviewed weekly; failed channels get killed, not rationalized.
6. Existing BargainHuntrs SEO/guides/email must link directly into the extension funnel, but cannot be the only funnel.

If nobody owns distribution, the honest recommendation is **do not build the extension yet**.

---

# 10. Alternatives considered

## Alternative A — pure-web BOLO / comp lookup tool

Build a web page where users paste a URL/title/UPC and receive comps/profit analysis, plus implement the missing BOLO matcher in the existing feed.

Pros:

- much cheaper;
- no Chrome review;
- no extension auth complexity;
- can validate demand for comps;
- uses existing web app and dashboard directly;
- easier iteration.

Cons:

- misses the exact sourcing moment;
- copy/paste friction means fewer analyses;
- looks like another generic calculator;
- no automatic retail-page habit loop;
- does not create the Coupert-for-resellers wedge.

Verdict: **best validation fallback**. If data validation is uncertain but cheap, this is a rational smoke test. It is not as defensible or habit-forming as the extension.

## Alternative B — do nothing / keep improving deal feed

Pros:

- zero new legal/data dependency;
- avoids scope creep;
- focuses existing affiliate/deal-feed revenue loop.

Cons:

- no reseller-grade moat;
- existing feed is dependent on scraping/affiliate quality;
- static catalog/comp weaknesses remain;
- cedes the “sourcing intelligence overlay” category to incumbents or a new entrant.

Verdict: correct if comp supply or distribution ownership fails.

## Alternative C — Amazon-first SellerAmp clone

Pros:

- proven buyer demand;
- clearer Amazon data ecosystem via Keepa/Creators API;
- easier product identity through ASIN/UPC.

Cons:

- direct competition with entrenched, feature-rich incumbents;
- requires Amazon eligibility/restriction data, seller-account integrations, FBA fee precision, Buy Box analytics;
- no meaningful wedge at our size;
- Amazon data costs and API constraints.

Verdict: reject.

## Alternative D — mobile-first retail-arbitrage scanner

Use existing Expo app: scan barcode in-store, fetch comps/margin.

Pros:

- retail arbitrage often happens physically in stores;
- barcode scanning can produce strong UPC matches;
- mobile app already exists.

Cons:

- mobile distribution friction is worse;
- App Store/Play costs/review/build complexity;
- camera scanning UX is significant work;
- does not help online sourcing/desktop research;
- same sold-comps dependency remains.

Verdict: promising P2/P3 complement, not first wedge.

## Alternative E — coupon/cashback consumer extension

Pros:

- proven consumer category;
- easier broad appeal.

Cons:

- explicitly rejected business model;
- cashback float and affiliate-volume requirements;
- crowded Honey/Coupert/Rakuten market;
- misaligned with reseller intelligence brand.

Verdict: reject.

## Final recommendation

**Build the extension only if the data gate passes.** The extension is the right strategic form because it owns the sourcing moment and creates a differentiated retail→eBay workflow. But it is not the cheapest validation, and the current codebase does not yet possess the crucial data feed. The rational path is:

1. validate comps first;
2. build the narrow Chrome MVP;
3. tie it to existing haul/BOLO/subscription infrastructure;
4. enforce distribution gates before expanding.

Anything larger before those gates is speculative scope creep.

---

## Addendum 2026-12-18 — eBay Partner Network (owner directive)

Owner directed signup at partnernetwork.ebay.com (EPN). Strategic note: EPN is NOT the monetization thesis (subscription remains primary — affiliate-as-core was explicitly rejected), but EPN creates a free incremental revenue layer: comp click-throughs from the extension panel to eBay listings carry affiliate tracking, so user purchases on eBay (flippers buy inventory on eBay too, not just sell) generate commissions at zero marginal cost. Implementation note for the build: wrap outbound eBay listing links with EPN rover tracking once approved. Secondary benefit: an active EPN relationship + developer account history plausibly strengthens the Marketplace Insights Growth Check application. File both signups together; both are in NEEDS_HUMAN (2026-12-18).

### EPN addendum update — account LIVE (2026-12-18)

Owner completed EPN signup same-day. Dashboard facts captured: commission 1%-4% of sale amount, **referral/attribution window only 1 day** — meaning rover links monetize only near-immediate purchases. Implication for the build: EPN revenue will be modest and incidental (correct — it was never the thesis); wrap outbound comp-listing links with rover tracking but do not distort UX for clicks. Campaign ID / tracking credentials to be pulled from the EPN dashboard when wiring (owner or agent with session access).
