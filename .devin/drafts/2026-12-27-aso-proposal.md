# ASO Proposal — BargainHuntrs iOS + Play listings (staged, not submitted)

**Date:** 2026-12-27 · **Author:** exec-growth (rotation b — ASO pass)
**Status:** DRAFT for owner review. Nothing submitted to App Store Connect or Play Console.
**Context:** First ASO pass for this brand. iOS listing live since ~Dec-11
(softwar.io-crawlable Dec-21); Play listing live (`com.bargainhuntrs.mobile`,
chrome-stats-indexed Dec-17) under the shared "PrimeTransit" publisher account.
`docs/store-listing.md` is the staged copy this proposal revises.

## Current listing state

- **iOS:** BargainHuntrs v1.0.0 (build 2), bundle `com.bargainhuntrs.mobile`,
  seller = the shared dev account. READY_FOR_SALE (approved Dec-11 after
  REJECTED→resubmit).
- **Play:** live listing, `com.bargainhuntrs.mobile`, publisher shown as
  "PrimeTransit" on third-party indexes. `targetSdkVersion 36`, minify+shrink
  ON in `app.json` — already satisfies the Aug-31-2026 API-36 floor and the
  Dec-26 minify recommendation.
- **Developer-name mismatch (flag):** `docs/store-listing.md` says developer
  "Reid Technology"; Play surfaces "PrimeTransit". Pick ONE public developer
  identity across stores before further submissions — inconsistency weakens
  brand-entity signals in both stores.

## Policy deltas to comply with (research Dec-25/26)

- **Play trader-status declaration due Feb-1-2027** — owner console login,
  same 2SV batch as the Apple unlock. (NEEDS_HUMAN already filed Dec-26.)
- **Play Age Signals API is live globally** — listing declares adults-only;
  if deal alerts ever get age-gating, plan signals on both stores.
- **Jan-27-2027 policy cluster: verified no-ops** — no READ_CALL_LOG /
  READ_CONTACTS / READ_SMS declared; location + FGS posture fine; no Play
  Billing anywhere so subscription-disclosure rule is N/A.
- **Apple v22 §2.3.14 (new):** screenshots/previews/feature graphics must
  relate to the app and carry no unverifiable claims or pricing — applies to
  every staged creative below.
- **Apple DPLA §3.2 / §2.5.19:** `DROPSHIP_PURCHASES_ENABLED=false` ships
  dormant in the binary — describe the dormant path in App Review notes
  (hidden-feature bans now carry program-termination language).
- **ASC hard stop Jan-12-2027:** new age-rating declaration sets required or
  updates block — gated on the Apple account unlock (open NEEDS_HUMAN).

## Fix first: profit-claim exposure in live copy

Current copy leans on profit outcomes — "Find it, flip it, profit", "buy low
and flip for profit", "Profit math — ROI and margin". Resale margins are
estimates, and outcome-forward phrasing is the unverifiable-claims pattern the
portfolio gate bans. Proposed reframes keep the hook but sell the *math*, not
the result.

## Proposed iOS metadata (apply at next submission / after ASC unlock)

| Field | Current | Proposed | Notes |
|---|---|---|---|
| Subtitle (≤30) | verify in ASC | `Arbitrage Deals & Margin Math` (29) | Leads with the actual product: feed + math, not a profit promise. |
| Keyword field (≤100) | verify in ASC | `arbitrage,reselling,deals,flipping,retail,price comparison,margin,alerts,clearance,discount` (91) | Title already covers "bargain"/"huntrs"; skip dupes. |
| Promotional text (≤170) | — | `Fresh arbitrage finds with the spread done for you — buy price, estimated resale, and margin on every deal. Watchlist your niches, get alerts when they drop.` (160) | Swappable without a build; "estimated" keeps §2.3.14 clean. |
| Description | verify in ASC | First line: "A live feed of resale-worthy deals with the margin math done for you." Keep affiliate-funding disclosure ("affiliate links fund the feed") — FTC 16 CFR 255 adjacency + honest monetization. | Describe features; no outcome promises. |

## Play listing updates (`docs/store-listing.md`)

- **Short description (≤80):** `Find it, flip it, profit — arbitrage deals from top retailers.` (76) → `Arbitrage deal feed — estimated resale margins, done for you.` (61)
- **Full description — revised bullets:**
  - Deals feed — fresh arbitrage finds with buy price, estimated resale, and spread *(was "sell price, and margin")*
  - Watchlist — save deals and refresh pricing on demand *(keep)*
  - Alerts — notified when deals matching your niches drop *(keep)*
  - Margin math — estimated ROI and spread calculated per deal; estimates, not payouts *(was "Profit math — ROI and margin calculated per deal")*
  - Aura points — earn for streaks, referrals, and community wins *(keep)*
  - Footer keep: `Free to join. Affiliate links fund the feed — you never pay a commission.` — accurate (Hunter tier is a subscription, not a commission) and satisfies inline-disclosure hygiene.
- **Intro line:** `BargainHuntrs surfaces resale-worthy deals so you can buy low and flip for profit.` → `BargainHuntrs surfaces resale-worthy deals — buy price, estimated resale, and spread on every find.`
- **Data-safety notes:** keep as drafted — name/email/phone (E.164), affiliate
  link-outs disclosed, encrypted in transit, adults-only selection retained.

## Screenshot plan (6.9" + iPad 13" — next binary or existing captures)

1) Deals feed — "Buy price. Estimated resale. The spread, done for you."
2) Deal detail / margin math — "The math before the buy"
3) Watchlist + alerts — "Your niches, watched"
4) Hunter HQ / aura — "Streaks, referrals, community wins"
No pricing overlays on creatives (§2.3.14) — subscription price lives on
/pricing, not in store art.

## Legal gates applied

- No profit/income guarantees — "estimated"/"math" framing throughout; banned
  words (verified/guaranteed/certified/secure) absent.
- FTC 16 CFR 255 — affiliate-funding disclosure kept inline in the listing.
- SaaS/subscription posture — no commission language; Hunter $9.99/mo is a
  subscription (verified live Dec-21), never tied to deal outcomes.
- Team voice only — "The BargainHuntrs Team"; owner personal name never in
  store copy (Dec-21 signature exception).
- Apple §2.5.19/DPLA — dormant dropship path disclosed in review notes.

## Needs owner

- Approve copy changes; Play edits are console-side (PrimeTransit account).
- Developer-identity decision (Reid Technology vs PrimeTransit) — pick one.
- ASC unlock (shared blocker) before iOS metadata/declarations can move.
