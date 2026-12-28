# Landing conversion audit — bargainhuntrs.com (2026-12-28)

exec-growth rotation (c). Scope: homepage conversion copy vs portfolio legal gates
(no unverifiable/income claims; banned words: verified/guaranteed/certified/secure).
Three concrete fixes — STAGED for owner review; nothing applied to the site.
Context: bargain v1.0.1 b4 hit READY_FOR_SALE Dec-28 — the landing page is now the
store listing's backlink destination, so metadata and on-page copy should tell one story.

## Fix 1 — SEO/OG metadata still carries the retired profit promise

`src/app/page.tsx` lines 6-28: title `"BargainHuntrs — Find It, Flip It, Profit | Deal
Discovery & Arbitrage"`, description `"...and maximize your profits."`, same strings
duplicated into openGraph, twitter card, and the og:image `alt` (line 20).

The hero H1 was already rewritten to the honest frame — "Find it underpriced. Check
the spread." + "numbers to verify before you spend a dollar" (HomePageContent.tsx
~L245-255) — but crawlers, link unfurls, and the og:image alt still promise "Profit".
Outcome-forward copy is the unverifiable-claims pattern flagged in the 12-27 ASO
proposal; store metadata and site metadata should use one voice.

Suggested replacements (apply to title / og:title / twitter:title / og:image alt /
twitter:description / description):

- title: `BargainHuntrs — Find It Underpriced | Deal Discovery & Arbitrage`
- description: `Live retail, auction, and clearance deals flagged on a recurring
  schedule. Track prices, get alerts, and estimate the margin before you buy.`

## Fix 2 — "Verified sellers" copy uses a banned word for a real process

`src/app/HomePageContent.tsx` ~L794-807: "Verified sellers get instant publishing —
no moderation queue." + list item "✓ Verified seller badge".

The mechanism is real — `users.is_verified_seller` flips via the admin approve
action in `bargain-api/app/routers/crm.py` (~L346) — but "verified" is on the
banned-word list (CuraDebt precedent) and reads to consumers as a vetting claim
stronger than an internal review step.

Suggested replacements:

- `Approved sellers publish instantly — no moderation queue.` (matches the actual
  admin `approve` action)
- badge item: `✓ Approved seller badge` — or state the check: `✓ Team-reviewed
  seller badge`

## Fix 3 — FAQ promises "forever" on a plan that can change

`src/app/HomePageContent.tsx` ~L714: "Free accounts see the full deals feed, get
daily email digests, and can use the Profit Calculator and Listing Generator
forever."

"Forever" is a permanence claim we can't warranty — plan scope changes by
definition. One-word fix keeps the punch and stays honest:

- `...can use the Profit Calculator and Listing Generator at no cost.` (or
  `on the free plan`)

## Checked, no change needed

- Hero badge "N live deals — all 20%+ off" — under-claims reality; the public feed
  enforces `min_discount = 0.50` server-side (`arbitrage.py` ~L104).
- "Potential savings on feed" tile — computed live from feed data, labeled
  potential. Acceptable.
- LiveActivityFeed — renders real public deals only, no fabricated names/events.
- Affiliate disclosure component present on the page (FTC 16 CFR 255) — inline,
  above the feed.
- "earn Aura" community copy — line ~L776 already qualifies "non-cash Aura
  recognition"; no payout implied.

## Legal gates applied

- No income/profit guarantee anywhere in proposed copy (Fix 1 removes the last
  instance in metadata).
- Flat-rate posture untouched — Hunter $9.99/mo mentioned only in FAQ verbatim
  pricing, unchanged.
- Affiliate disclosure preserved; no outbound claims added.
- Brand/team voice only — no owner name.

## Handoff

Applying Fixes 1-3 touches `src/app/page.tsx` (metadata block) and two strings in
`src/app/HomePageContent.tsx` — a ~10-line diff + `pnpm build:cf` + `pnpm run deploy`.
Owner decision: approve edits as staged, or adjust wording first.
