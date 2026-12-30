# The Dropship Machine — consolidated spec (owner-approved direction 2026-12-29)

> Consolidates the four owner decisions from the 2026-12-29 strategy session:
> (1) own storefront, not Shopify/Amazon; (2) TikTok Shop as channel #1;
> (3) SI-driven product selection — trend firehose + user requests + comps validation;
> (4) US-warehouse-only sourcing driven by TikTok SLA math.
> Cost budget: $0 fixed. Pay-per-order and revenue-share only.
> This document supersedes the affiliate-centric sections of 16K_MONTHLY_GROWTH_PLAN.md
> and the social-first-only framing of SOCIAL_FIRST_30D.md (video engine survives as additive).

## 1. What we are building

A lean, SI-automated commerce machine in two channels sharing one catalog/backend:

- **TikTok Shop (channel #1, demand engine)** — 6% referral, creator affiliate network
  does the selling (we set commission ~10-20%). Marketplace demand exists on day one;
  no audience-building prerequisite.
- **Own storefront (channel #2, owned asset)** — highest margin, email capture,
  unbannable. Lives behind the video content engine for traffic.

NOT a marketplace for other sellers in Phase 1. Phase 2 (seller platform) unlocks only
after Phase 1 proves money — see §8.

## 2. Value proposition (the honest version)

- Storefront software is commodity — not the value prop.
- Phase 1 buyer-facing: discovery impulse + price + US-warehouse speed. The content
  is the marketing; the store just doesn't fumble the catch.
- Phase 2 seller-facing (the real business): "Shopify+apps costs $150-300/mo before
  your first sale and nobody tells you what to sell. We give the whole machine —
  storefront, fulfillment, automated listings, order routing — zero monthly fee,
  and SI tells you what sells with real margin math. We only make money when you do."
- Portfolio unfair advantage: deal/trend signals, comps validation, ClipStakes
  creative, Notyced marketing ops, entity/legal structure — already owned.

## 3. Supply chain — CJ Dropshipping as invisible backbone

- CJ free account; pay-per-order, no subscription. Public documented API.
- **HARD RULE: US-warehouse items only.** TikTok SLA: dispatch scan within 2 business
  days, delivery within 6, auto-cancel at 5 without tracking. CJ US processing is
  1-3 business days — fits with zero slack. China-direct (7-16d) would kill the shop.
- Sourcing filter (all must pass): US warehouse + in-stock + supplier fast-processing
  history + weight <2lb ideal + no batteries/liquids/legal exposure + comps-validated
  spread ≥$12 + retailer/supplier return window compatible with 30-day buyer returns.
- Custom sourcing by URL/image exists at CJ — powers the user-request flywheel (§5).
- IP/brand filter is a HARD GATE: no character toys, team logos, designer dupes —
  one IP complaint = Stripe problem. Legal-advisory pass before first listing.

## 4. Product selection — three tiers in priority order

1. **User requests** (strongest signal — stated demand, proprietary).
   User says "looking for X" → SI sources via CJ custom sourcing → margin-validated →
   listed → requester notified first. Bones already exist in codebase: DropshipWatch/
   DropshipChannelVote + watch/save endpoints from the retired pools model — reuse, don't rebuild.
2. **Comps-validated trends** — firehose (Amazon Movers&Shakers, Google Trends,
   TikTok Creative Center, CJ/Zendrop trending, AliExpress dropshipping center — all free)
   filtered through: comps real-sold-price validation, saturation check, fit scoring.
   Fast turnover: list fast, ride wave, kill fast when margin compresses.
3. **Evergreen curated catalog** — permanent-demand "as seen on TikTok" genre items
   so the shop never looks empty.

Speed is an edge: trend detected → listing live in hours (SI automation), not days.

## 5. The SI automation layer (what we build)

- **Listing generation**: photos/4-pic constraint → title, bullets, description, price.
  4-pic limit is intentional design: forces quality, Instagram mental model, fast pages.
- **Pricing engine**: comps-validated market price → markup with floor rules →
  TikTok fee (6%) + creator commission + product/ship cost + return-reserve math baked in.
- **Order routing**: sale (either channel) → CJ order with buyer ship-to → tracking
  extracted → synced back to TikTok Shop (SLA-critical, automated, monitored) / storefront.
- **SLA watchdog**: per-order countdown vs 2-day dispatch SLA; escalation queue before
  breach, never after. Supplier stock monitoring — delist on stockout instantly
  (overselling = SLA breach = shop death).
- **Customer service drafts**: SI drafts, human-review queue sends. Portfolio rule:
  nothing auto-fails silently to a customer.
- **Exception queue**: order failures, cancellations, returns — human review, always.


## 5b. BargainHuntrs Lens — the extension is three assets in one

The existing Chrome extension (v0.1.0, submission package staged) is not a side project —
it plugs into the machine at three points:

1. **Shared brain** — the Lens already computes retail-price vs eBay-sold-comp spread
   (comp_service backend). That IS the margin-validation engine of tier-2 product
   selection. One infrastructure, two faces — no duplicate work.
2. **Demand-capture interface** — enhance the Lens with a "request this product" button:
   a user browsing ANY retail site can flag an item into our sourcing flywheel without
   ever visiting our site. Every lookup a Lens user performs is also a proprietary
   demand signal feeding tier-1/tier-2 selection — resellers telling us what they're
   researching, in real time, for free.
3. **Phase-2 seller funnel** — the Lens audience IS the reseller demographic. When the
   seller platform opens, the extension is the acquisition channel: "you research flips
   with us — now sell them on the machine." No cold acquisition cost.

Lens enhancement workstream (ordered): finish Chrome Web Store submission (screenshots
with real comps post-pairing) → "request this product" wiring into the flywheel →
demand-signal aggregation into the selection pipeline.

## 6. TikTok Shop operating constraints (verified 2026-12)

- 6% referral fee, no setup fee. Creator commission set by us (10-20% typical).
- SLAs: dispatch 2bd / deliver 6bd / auto-cancel 5bd. Metrics: LDR, OTDR, NRR — breach = suppression/suspension.
- Shipping: Seller Shipping via CJ tracking upload (automated). TikTok Shipping/FBT
  don't fit the dropship model (FBT = pre-positioned inventory = capital).
- Returns: TikTok buyer-friendly; return reserve priced into every listing.
- Verification: owner-side — government ID + entity (Reid Family Estates LLC docs in hand) + W-9/bank.

## 7. Storefront (own channel) — lean spec

- Next.js on Cloudflare Workers (portfolio standard) — edge-fast, near-zero cost.
- Stripe checkout (exists). No monthly fee to operate; revenue-share economics.
- Email capture on every order + request feature signup — owned-audience hedge.
- 4-pic product pages, sub-second loads, zero third-party scripts.
- Buyer ask feature ("tell us what you're looking for") prominent — feeds tier-1 selection.

## 8. Phase gates — no moving goalposts

- **Phase 1 exit criteria** (→ Phase 2 unlock): ≥30 days live on TikTok Shop,
  ≥$500 net margin, SLA metrics green, returns process proven on real cases.
- **Phase 1 kill criteria**: 60 days live with <$100 net margin OR TikTok suspension
  for cause (not paperwork) → postmortem, machinery redeploys to portfolio.
- **Phase 2** (seller platform): multi-vendor, Stripe Connect payouts, marketplace-
  facilitator tax review FIRST (legal gate), "post 4 pics" seller onboarding.
  Not specced until Phase 1 exit — no premature machinery.

## 9. Owner-side gates (NEEDS_HUMAN)

1. TikTok Shop seller verification — gov ID + entity + W-9/bank (~20 min, phone in hand).
2. Brand/shop name decision — one name used across TikTok Shop + storefront.
   Recommendation pending owner pick: NOT "BargainHuntrs" for the shop brand if
   Phase 2 seller-platform is the endgame (buyer-name, not seller-name).
3. Legal-advisory pass before first listing (IP gate + seller-of-record review).

## 10. What we are NOT doing

- Not building supply chain — CJ already solved it.
- Not selling on Amazon/eBay — retail-arbitrage dropshipping is banned/hot there.
- Not building the seller marketplace first — cold-start death.
- Not paying monthly software fees — every component is pay-per-result or portfolio-owned.
