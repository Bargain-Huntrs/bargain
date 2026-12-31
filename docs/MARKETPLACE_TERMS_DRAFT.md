# Marketplace Legal Pack — DRAFT v1 (owner review required before any use)

**Status: DRAFT — not in force. Prepared 2026-12-31 for owner review.**
**Self-counsel note: standard commercial marketplace drafting, no regulated-domain
exposure. Recommended: one pass by real counsel before scaling past the founding
cohort ($500-1500, once), but adequate for validation-stage operation as drafted.**

Both documents below are written to match the mechanics AS BUILT — every clause
cites the system behavior it describes. Where the owner decision is still open
(commission rate), the draft uses the current build default (10%) and marks it.

---

## PART A — Partner Seller Agreement

*Effective upon partner approval. Presented at application time; continued listing
constitutes acceptance. Version date: [upon adoption]*

### 1. The relationship

BargainHuntrs ("the platform") operates a feed-first marketplace. You ("partner")
own your inventory, set your final price, and ship your items. The platform
provides demand distribution, listing tools, pricing intelligence, payment
processing, and buyer service. Partners are independent sellers — not employees,
agents, franchisees, or joint venturers of the platform.

The platform does not compete with partners: the platform sells no inventory of
its own on the marketplace and never will. *(vision §3 — platform-never-competes
is a recruiting weapon; keep it contractual, not just marketing.)*

### 2. Listings and content

- Every listing must show **real photographs of the actual item** — minimum one,
  standard four. Stock photography alone is prohibited for one-of-one items.
- Condition must be described honestly using the platform's condition ladder
  (new / like new / good / fair / for parts). Secondhand condition is disclosed
  in the first sentence of every description — this is the anti-mismatch design
  and it is not optional.
- Platform SI tools may draft listing copy from seller input; the seller reviews
  and owns final content. The platform may correct factual category or condition
  errors with notice.
- Prohibited items include: weapons, drugs, supplements and ingestibles,
  medical devices, children's products subject to mandatory federal certification,
  recalled items, counterfeits, items the seller may not legally sell, and
  anything requiring licensing the seller does not hold. *(mirrors the legal
  exclusions already hard-coded in the selection pipeline — CPSIA/FDA exposure
  sits with the merchant of record, and partners are the merchant for their goods.)*

### 3. Pricing intelligence

The platform provides sold-comparables pricing data at listing time ("the oracle").
It is advisory market data, not an appraisal, valuation, or guarantee of sale
price. Sellers set final prices. The platform displays pricing-context data
publicly as part of its transparency design.

### 4. Fees

- **Commission: 10% flat** *(build default — OWNER DECISION PENDING, NEEDS_HUMAN
  2026-12-30; if the owner picks another number, this clause and all copy update
  together)* of the item sale price, charged only when an item sells. The rate in
  effect at the moment of listing is snapshotted onto the listing and applies to
  that sale — rate changes never retroactively affect live listings.
  *(as built: commission_rate snapshot on the item row)*
- No listing fees. No monthly fees. No payment-processing surcharges to sellers.
- Optional flat-fee "boost" promotion may be offered; boosts are always labeled
  Sponsored to buyers and never affect organic ranking beyond their stated weight.
- Shipping is charged to buyers at a flat published rate and passes through the
  platform's economics as described in the payout section.

### 5. Fulfillment

- Partners must dispatch sold items within **2 business days** of order
  confirmation, with tracking. *(the SLA watchdog sweeps this hourly — as built)*
- Repeated or unexcused SLA breaches affect trust standing and may lead to
  suspension under Section 8.
- Partners ship using their own materials and carrier accounts unless the
  platform provides labels.

### 6. Returns and refunds

- **All sales carry a mandatory 30-day return window** for buyers, any condition.
  This is a platform-wide trust commitment and a condition of selling.
- For items under $25, refunds may be issued without requiring physical return
  ("returnless refund") at the platform's discretion — the cost of return
  logistics often exceeds item value at this tier.
- Returns above $25 may require physical return or human review per the
  platform's returns engine.
- Refund costs are allocated per fault: item-not-as-described and condition
  disputes are the seller's responsibility; buyer's-remorse returns within the
  window are shared platform risk while the trust model matures. *(NEEDS OWNER
  CONFIRM — vision §5 refinement is still an open decision; the build currently
  treats returns as platform-cost. This clause must match the final decision.)*
- Fraudulent-return abuse is investigated; partners receive actual review by a
  human before any debit, and may present evidence.

### 7. Payment and payouts

- Buyer payments are processed by the platform via Stripe. Funds are held until
  delivery confirmation plus a short dispute window, then paid out to the
  partner's Stripe Connect account. **Payouts are never made from platform
  funds in advance of sale proceeds.** *(house rule 7 + as built:
  delivery-triggered transfers)*
- New partners begin on a probation trust tier: a limited number of live
  listings (currently 5). The limit relaxes automatically at a published
  proven-order threshold (currently 15) — no application, no review, no human
  bottleneck. *(as built: probation → trusted auto-graduation)*
- Partners must complete Stripe Connect onboarding, including tax identity
  information. The platform reports earnings as required by law (1099-K/1099-NEC
  as applicable).
- Sales tax on marketplace sales is collected and remitted by the platform
  where marketplace-facilitator laws apply.

### 8. Enforcement — fix before strike

- Policy issues are handled humanely and transparently: the partner is told
  **what happened and what corrects it**, in writing, with reasonable time to
  fix it. Suspension always includes the reason and the path back. There are no
  silent algorithmic terminations. *(this is contractual because it is the
  differentiation — vision §4 row 6; the system already refuses noteless
  suspensions)*
- Immediate suspension without a correction window is reserved for illegal
  items, fraud, or safety issues.
- Partners may reply to any enforcement notice and reach a human.

### 9. Liability and IP

- Partners warrant they own or may legally sell listed items, and that listings
  do not infringe third-party rights. Partners are responsible for their items'
  safety and legality.
- The platform's liability is limited to the commission actually retained on the
  transaction(s) giving rise to the claim, to the maximum extent permitted by law.
- Partners grant the platform a license to display listing content for sale
  and marketing of the marketplace.

### 10. Term and termination

Either side may end the relationship at any time. Open orders are completed or
refunded. Sections on liability, payment of amounts owed, and dispute resolution
survive.

---

## PART B — Marketplace Terms of Sale (buyer-facing, condensed)

*To be incorporated into the site Terms and linked at checkout.*

1. **The price shown is the price paid.** No hidden fees at checkout, ever.
   Shipping is a flat published rate shown before payment.
2. **30-day returns, any condition.** Contact support or use the one-tap return
   on your order page. Items under $25 may be refunded without return shipping.
   **Our commitment: refunds process in hours, not weeks.**
3. **Condition honesty.** Secondhand items say so in the first sentence of every
   description. Photos are of the actual item, not stock imagery, wherever the
   item is one-of-one.
4. **Pricing transparency.** Where available, listings show how the price
   compares to real recent sold prices for the same item elsewhere.
5. **Sponsored placement is always labeled.** Sellers may pay a flat fee for
   visibility; it never hides, and it never outranks a genuinely better deal
   beyond its stated weight.
6. **Disputes.** Buyers may dispute within the return window. A human reviews
   disputes — no automated-only resolution.
7. Sellers on the marketplace are independent partners. The platform provides
   the marketplace, payment processing, and buyer service, and stands behind
   the commitments above.

---

## Open items this draft cannot close (owner decisions needed)

1. **Commission rate** — 10% throughout as the build default; confirm or change.
2. **Returns cost allocation** — Section 6 fault-split needs the owner's final
   returns-refinement decision (vision §5/§9).
3. **Insurance timing** — product-liability exposure note from the dropship
   legal review carries over to partner categories; not validation-blocking.
4. Real-counsel pass before scaling past founding cohort — recommended, not blocking.
