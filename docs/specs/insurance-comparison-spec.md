# Insurance Comparison — Partner-Embedded Test (SPEC DRAFT, not approved)

> Owner question 2026-12-22: "users want to shop around for inexpensive insurance rates — can we provide that service?"
> Status: scaffold only. Nothing here ships without owner approval + legal-advisory review of compensation structure.

## Why partner-embedded and not self-built

Insurance rates are personalized (zip, record, credit, vehicle) — there is no public rate table to aggregate like product prices. Real quotes require carrier relationships and a licensed agency behind them. The viable paths:

| Path | Cost | Time | Compliance exposure |
|---|---|---|---|
| Partner embed (this spec) | ~0 | days | partner carries the license; ours is limited but NOT zero — comp structure decides |
| Own licensed agency | high | months+ | full producer licensing per state |

## Partner options researched (2026-12-22)

1. **Compare.com — Car Insurance Calculator API** (best test fit)
   - Real rates in seconds, NO long forms — anonymized data from 8M+ quotes
   - API, widget, white-label, or co-branded. partnerships@compare.com
   - User sees realistic numbers instantly → then clicks through to carrier flow for exact quote
2. **Insurify — affiliate / co-brand / white-label API**
   - $10–15 per qualified lead (published range), comparison across multiple carriers
   - They are the licensed agency — compliance rides on them
   - affiliates@insurify.com
3. **EverQuote** — ~$7/auto lead, CPL model

## Proposed minimal test (the honest cheap version)

- One new page on bargain-web: `/insurance` — "compare car insurance rates"
- Compare.com calculator widget or API embedded → instant ballpark rates with zero forms
- Clickthrough to Insurify/co-branded flow for exact quotes → per-lead commission
- Copy rule: NO savings promises, no "cheapest" claims — plain "see what rates look like in your zip"
- Brand frame: BargainHuntrs neutral — this is a money-saving tool, adjacent to but separate from the arbitrage core

## Open questions before any build

1. **Demand evidence** — owner to confirm where user requests were seen (support inbox? direct asks?)
2. **Legal-advisory gate** — referral compensation for insurance can trigger licensing requirements in some states; structure must be pure marketing-referral, reviewed before ship
3. **Brand fit** — does an insurance vertical dilute the arbitrage positioning? (owner call)
4. **Revenue expectation setting** — leads convert at low rates; realistic early revenue is small

## Effort estimate if approved

Page + embed + tracking: ~1 day agent work. Partner onboarding emails: owner yes-gated sends.
