# Bargain Huntrs — The Marketplace Vision (owner-directed 2026-12-30)

> "We are the new future of shopping. Outsmart the old giants. The king of dropshipping."
> This document consolidates the owner's 2026-12-30 directives: feed-first marketplace,
> partner-shipped inventory, commission economics, best-in-world customer service.
> It supersedes the channel framing of DROPSHIP_MACHINE_SPEC.md where they conflict —
> the spec's machinery (SLA watchdog, comps brain, listing factory, order routing) survives intact.
> Research basis: sourced seller/buyer pain data 2025-2026, cited inline.

## 1. The enemy's wounds — what the research actually shows

### Seller pain (sourced)

**Amazon** (SmartScout Voice of the Seller 2025; Marketplace Pulse 2026 Seller Index; Business Insider 2026-04):
- 49% of sellers cite platform fees as top-2 margin pressure; 46% cite ad spend — both platform-controlled costs
- 35% of sellers have experienced account suspension — algorithmic, no warning, no due process, "related account" guilt-by-association
- 2/3 of sellers believe Amazon is not a fair marketplace; 46% say support has worsened, 60% say it actively holds back their business
- DD+7 payout delays + ad costs deducted from proceeds killed seller cash float; 47% report YoY margin decline

**eBay** (seller community, 2025):
- Fee stack now includes a cut of shipping costs; store fee up to $299/mo
- Promoted-listings attribution trap: ONE click on a promoted listing = ad fees on ALL sales of that item for 30 days, even from buyers who never saw the ad
- Organic visibility widely believed dead without paying; veteran sellers report sales down 50-60% YoY

**Walmart Marketplace** (marketplace policy docs; seller reports 2025):
- Price-parity bot: if your item is cheaper ANYWHERE else including your own website, listing auto-unpublished — no negotiation
- Brutal metrics: cancellation <2%, on-time delivery >90%, valid tracking >99%, rolling 30 days
- Suspensions without warning during peak season; sellers lose nearly all chargeback disputes

**Shopify** (failure analyses 2025-2026):
- Real cost $150-300/mo before first sale (rent + apps + theme)
- "A store with no traffic is a shop in a desert" — zero traffic is the DEFAULT; demand generation is entirely the seller's problem
- CAC > customer value silently bankrupts most stores; average conversion 2-3%

**TikTok Shop** (creator/seller reports 2025):
- Random violations, bans without explanation, AI-staffed account managers, 95% US layoffs — support collapse
- BUT: the demand engine is real — it's the only platform where distribution is built-in

**Mercari/Poshmark/Whatnot** (Trustpilot/community 2025):
- Shipping weight-adjustment gouging (sellers charged $95-140 adjustments into negative balances)
- Seller protection failure on fraudulent returns; buyers burned by bid manipulation; support black holes

### Buyer pain (sourced)

- Amazon shoppers' #1 frustration: shipping/delivery (26.4%), then price games (14.1%), quality (10.7%), "too many similar results to sift through" (9.8%) — search-first discovery is failing
- Fake reviews: 77% of buyers are influenced by reviews, only 33% fully trust them
- Hidden checkout fees hit 21% of marketplace shoppers; fake discounts (inflate-then-slash) 22%
- Counterfeits, listing-vs-reality mismatch, returns hassle
- Gen Z trust signal: influencers/endorsements at 3x the Boomer rate — social proof is shifting to creators

## 2. What sellers and buyers actually want (the inversion list)

**Sellers want:** keep more of each sale · demand brought TO them · know what to sell and at what price · human support and due process before punishment · fast predictable payouts · zero listing friction · a platform that never competes against them · fair protection from return fraud

**Buyers want:** the price shown is the price paid · fast predictable delivery · item-as-described with real recourse · trustable signals · discovery instead of homework · a human when it breaks

## 3. The business model (locked by owner 2026-12-30)

- **Marketplace, not storefronts.** Partners hold inventory and ship. We are the sales channel + merchant-facing layer, taking commission on sales.
- **Feed-first, not search-first.** Products are the atomic unit, distributed algorithmically through the existing deal-feed infrastructure. Sellers never build or decorate a store. Demand distribution is the PLATFORM's job — the structural inversion of Shopify.
- **Two inventory types, two mechanics:**
  - Commodity items (CJ US-warehouse catalog, multi-seller) → buy-box competition when density exists
  - One-of-one finds (the reseller soul) → standalone, scarcity ("1 available") as conversion weapon
- **Revenue:** flat commission (owner to set number) + flat-fee "boost" promotion (Sponsored-labeled, no auction machinery in v1)
- **4-photo onboarding.** Seller snaps 4 pics; SI writes title/description, prices against real sold comps. Nobody else embeds the arbitrage brain.

## 4. The dropshipping worst-case catalog — and the engineered answer to each

| # | Worst case (sourced) | Our answer — built, not promised |
|---|---|---|
| 1 | Phantom inventory: supplier claims stock, orders come, nothing ships | Real-time stock sync, instant delist on stockout (SLA watchdog, already specced). Overselling = shop death, so it's automated, not aspirational |
| 2 | Fake-supplier scams: pay, they vanish | CJ is the vetted backbone (US warehouses, tracked history); partners are vetted humans with payout delays — nobody anonymous ever touches buyer money |
| 3 | Shipping-time lies: "3-5 days" that's really 25 from China | HARD RULE already in spec: US-warehouse only, 2-day dispatch SLA enforced by countdown per order, escalation BEFORE breach |
| 4 | Quality mismatch: item-not-as-described flood | 4-real-photos standard (no stock-photo-only listings on unique finds), SI claim-filter on descriptions, evidence-based dispute resolution |
| 5 | Race-to-bottom price wars + razor margins | Comps-validated pricing at listing time — sellers price with data, not panic. Margin floor rules baked into the pricing engine |
| 6 | Account suspension without due process (Amazon's worst sin) | Fix-before-strike: policy issue → partner notified → correction window → only repeat/bad-faith escalates. Humans in the loop. Published rules |
| 7 | Chargeback/return fraud against sellers | Evidence chain: tracking + photo-at-listing + delivery confirmation; return-abuse scoring on buyers (same as Amazon excludes abusive returners) |
| 8 | IP/counterfeit catastrophe | Hard IP gate already in spec — no brands, characters, logos, dupes. One IP complaint = existential, so it's a pipeline gate, not a guideline |
| 9 | Support black hole everywhere | SI drafts + human-review sends (portfolio rule) — response SLA measured in hours, published, and it's a marketing weapon ("a human answers") |
| 10 | Platform competes with its own sellers (Amazon private label) | Written policy: we never sell first-party inventory on the marketplace. Ever. The platform eats commission only |

## 5. Returns policy — the trust weapon (owner directive, refined)

Owner directive 2026-12-30: 30-day returns mandatory for all sellers, any reason,
seller-funded, or they can't use the platform.

**Refinement required by economics (agent recommendation, needs owner confirm):**

- "Unopened items only" is REJECTED — it's worse than Amazon/estate standard, breeds
  dispute hell (what counts as opened?), and contradicts the best-service-in-the-world
  positioning. Buyers can't evaluate an item without opening it.
- "Seller pays return shipping" is economically irrational on low-ticket items:
  return shipping + processing often costs 75-100%+ of item value on sub-$20 goods.
  Amazon/Walmart/Target's answer — now industry practice (59% of major retailers):
  **returnless refunds** ("keep it") below a price threshold.
- ADOPTED POLICY (pending owner yes):
  1. 30-day any-reason returns, every seller, no exceptions — the trust weapon
  2. Under ~$25 items: returnless refund — buyer keeps item, full refund. Seller cost
     is the unit only (usually less than return shipping would have been). Priced into
     the return reserve in margin math already
  3. Over threshold: buyer returns, seller-funded label, refund on scan
  4. Return-abuse scoring protects sellers: serial returners flagged, evidence-based denial
  5. "Refund in hours, not weeks" — speed of refund is the service differentiator

## 6. Futuristic surface (owner directive: "make this website futuristic")

Buildable, not gimmicks:
- **The feed IS the store** — full-bleed product cards, swipe-native, video-first where content exists
- **The comps oracle is visible** — every listing shows real sold-price data publicly: "this item sells for $X-Y elsewhere." Radical transparency as trust — no competitor dares show this because their sellers overprice. Ours can't, because the machine prices it
- **60-second listing** — phone camera → live listing, SI does everything between
- **Edge-fast** — sub-second loads (already proven: bargain-web worker + edge shim)
- **Live-shopping ready** — the TikTok LIVE unlock feeds the same inventory

## 7. Trust machinery (non-negotiable, carries from spec)

- Merchant-of-record accountability with partner vetting, first-cohort hand-picked from the existing BargainHuntrs reseller community
- New-partner throttle: velocity caps until 10-20 proven orders
- Payout on delivery confirmation via Stripe Connect; 1099-K machinery
- SLA watchdog, exception queue, human review — already specced, unchanged
- Marketplace-facilitator sales tax handling on own storefront; TikTok handles it on that channel

## 8. Phase gates (unchanged in spirit, restated)

- v1: feed ingestion of partner items + flat boost + commission engine + returns machine
- v2: buy box activates on commodity overlap
- v3: competitive overlay promotions when density justifies
- Kill criteria unchanged: honesty about failure is portfolio doctrine

## 9. Open owner decisions (NEEDS_HUMAN)

1. Commission number — recommendation: one flat rate, simplicity is the marketing
2. Returns refinement confirm (§5): returnless-under-threshold + any-condition vs original unopened-only framing
3. First-cohort partner recruiting: approve hand-picking 5-10 from existing users
4. Product-liability insurance decision carried from DROPSHIP_LEGAL_REVIEW (not a blocker at validation volume, blocker before scale)


## 10. Channel architecture — owner decision 2026-12-30 (supersedes TikTok-first framing)

**The flagship is the homeland. TikTok Shop is demoted from channel #1 to optional satellite.**

Reasoning (owner instinct + research confirmation):
- TikTok Shop's 2-day dispatch SLA is enforced by auto-cancel + strikes against the SHOP.
  Partner inventory ships on partner behavior we don't control — one bad partner burns
  the entire shop account. Structurally incompatible with the marketplace model.
- TikTok Shop enforcement is random/algorithmic (bans without explanation, AI-staffed
  support, per 2025 seller reporting) — it is rented land with a capricious landlord.

Therefore, split by CONTROL:
- **Partner inventory (uncontrolled shipping) → flagship only.** Never exposed to
  TikTok's SLA clock.
- **CJ-catalog items (automated end-to-end fulfillment we control) → may ride TikTok
  Shop later as a satellite channel**, because the SLA is genuinely hittable there.
  If banned: zero structural damage.
- **TikTok-the-content-platform ≠ TikTok-Shop-the-transaction-layer.** Organic content,
  LIVE selling, audience building on TikTok/Shorts/Reels remains core demand generation —
  it's free and nothing breaks if an account dies. We use their distribution; we never
  depend on their permission to transact.

Demand-generation assets replacing the marketplace-demand crutch:
1. ClipStakes content engine — video at near-zero marginal cost, in-house, permanent
2. Existing deal-feed audience — the feed and its traffic already exist
3. Partner network bootstrap — every seller promotes their own items (Poshmark/Depop growth model)
4. Own creator-affiliate program — commission-tracked links; affiliate/click-tracking
   machinery already exists in the codebase. The TikTok creator network concept,
   replicated without TikTok's permission
5. Email capture on every transaction — the unbannable owned asset
6. Economics: no 6% referral + no forced creator commission — flat commission can
   undercut every competitor AND we keep all of it


## 11. Fulfillment architecture — "same-day with Prime" (owner directive 2026-12-30)

The marketplace's fulfillment is two-tier:

**Tier 1 — "Get It Today" (Prime-powered same-day):**
- Active where buyer AND seller are inside a Prime courier coverage zone (Atlanta-first)
- Seller experience: pack, hand to courier at their DOOR — no post office, no labels.
  Nobody in peer resale offers doorstep pickup; recruiting weapon
- Buyer experience: ordered in the morning, delivered by evening — a claim Amazon
  cannot match for distributed resale inventory (their same-day is warehouse-bound)
- Economics: courier cost >> USPS label, so same-day is buyer-paid premium or
  reserved for higher-ticket items — priced openly, never subsidized into a hole
- Returns inversion: courier porch pickup for returns in coverage zones — the most
  hated chore in ecommerce, deleted
- Intercompany: Prime bills Bargain at rate-card prices per delivery — HQ accounting
  records both sides. Nothing is free (portfolio doctrine)
- "Powered by Prime delivery" badge = the vertical-integration story:
  same-day with zero warehouses — distributed inventory + distributed couriers

**Tier 2 — standard tracked shipping everywhere else:**
- Platform-generated labels/QR codes (seller scans at drop-off — no printer needed)
- SLA watchdog unchanged: 2-business-day dispatch countdown per order

**Launch geography doctrine (forced by this architecture): density-first, city-by-city.**
Atlanta is launch city: founding sellers, buyer marketing, courier coverage all
concentrated. Thin national spread is marketplace death; one-city density is magic.
Every new Prime coverage zone automatically unlocks a marketplace zone — the two
ventures expand together, each dragging the other.
