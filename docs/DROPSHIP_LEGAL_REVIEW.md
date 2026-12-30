# Dropship Machine — Legal Review (pre-launch gate, required by DROPSHIP_MACHINE_SPEC)

Reviewer: legal-advisory (self-counsel) · Date: 2026-12-29 · Scope: Phase 1 (own-label selling on TikTok Shop US + later own storefront), CJ Dropshipping as invisible supplier.

**Verdict: LEGAL-FIX — four items must land before first listing; two owner decisions; one NEEDS-COUNSEL.**

## Findings

| # | item | issue | fix |
|---|------|-------|-----|
| 1 | Sales tax — TikTok channel | LOW RISK, resolved by structure: TikTok Shop is a marketplace facilitator in every US state with such laws — TikTok, not us, collects and remits sales tax on marketplace sales | No action for Phase 1 TikTok. Flag for the own-storefront channel: the moment we sell on our own domain we owe collection in states where nexus exists (economic nexus thresholds — realistically only home state at launch volume); decide before storefront launch, not now |
| 2 | Returns/refunds | We are merchant of record — consumer-protection law and TikTok's own returns policy (buyer-friendly, ~30 days) apply; CJ's supplier return windows are shorter and RMA-gated — the mismatch is a cost-of-business, not a legal blocker, but a written refund policy is legally required on any owned surface | Publish returns policy at the shop; price the reserve (already in margin math: RETURN_RESERVE) |
| 3 | Product liability | **The big one.** Selling imported goods as merchant of record makes US the liable party in the US — no US manufacturer stands behind these products. CPSC categories carry real exposure: children's products (CPSIA — tracking labels, certs), anything ingested/applied to skin, lithium batteries, high-power electrical | Hard category exclusions in the pipeline (fix #4); product liability insurance quote before scaling — owner decision; NEEDS-COUNSEL if any children's/product-safety-regulated category is ever considered |
| 4 | Category exclusions in fit_flags | Current gates cover IP brands + hazmat keywords only — insufficient. Must exclude: toys/children's products, supplements/ingestibles, cosmetics/skincare-with-claims, medical claims devices, anything battery-containing above trivial power, laser products above class 1 | Extend fit_flags with a CPSIA/regulated-category regex + hard-skip verdict before any listing goes live — small code change, big exposure removal |
| 5 | FTC 16 CFR 255 endorsements | Creator affiliates are paid endorsers — disclosure required. TikTok's own affiliate system handles disclosure labeling on-platform for content posted through it | Verify at listing time that creator content flows through TikTok's affiliate tooling (it does by default) — no independent action needed; never repost creator content off-platform without the disclosure intact |
| 6 | Marketing claims (house rule 2) | Listing copy must avoid unverifiable claims — no "guaranteed", no fake scarcity/countdowns, no invented review counts. TikTok actively enforces this too | The listing factory generates titles only today — when description generation lands, claims-filter belongs in it |
| 7 | Customer data | We receive buyer PII (name/address/phone) for fulfillment — processing it for shipping is fine; using it for marketing requires consent; the own-storefront privacy policy already exists at bargainhuntrs.com/privacy and covers retail | No action Phase 1; never reuse order PII for marketing without consent basis |
| 8 | Entity consistency | Selling through Reid Family Estates LLC — the entity docs already exist for verification; the W-9/bank setup is inside the owner verification task | Covered by NEEDS_HUMAN item — no separate action |
| 9 | Income claims (Phase 2 preview) | When the seller marketplace launches, any "what sellers earn" messaging is an earnings claim — FTC business-opportunity rule territory | Not a Phase 1 issue; flagged now because Phase 2 marketing will hit it — NEEDS-COUNSEL at that time |

## Owner decisions before first sale

1. **Product liability insurance** — a basic ecommerce product-liability policy runs roughly $500-1500/yr at this scale. My recommendation: yes before meaningful volume, but it is NOT a hard blocker for the 2-week validation listing batch at trivial volume — it IS a blocker before scaling past validation. Your call.
2. **Accept that some valid products are off-limits forever** — the category exclusions (kids' toys, skincare, supplements) include genuinely viral items. We sell the unregulated long tail. Agreed?

## NEEDS-COUNSEL items (exceed self-counsel authority)

- Product liability exposure structure (insurance adequacy, entity shield sufficiency) — consult when volume justifies, or immediately if any regulated category is ever considered.

## What is NOT a problem (checked, cleared)

- Sales tax on TikTok channel: marketplace facilitator — TikTok handles it
- Dropshipping legality itself: being merchant of record with a supplier fulfilling is ordinary retail — legal everywhere in the US
- CJ as supplier: no exclusivity or agreement issues at our volume; standard terms
- The multipack pricing strategy: no legal dimension — ordinary retail pricing freedom

## Sign-off gate

Items #2 (written refund policy), #4 (category exclusions in fit_flags) must land in code/copy before the first listing. Owner decisions 1-2 recorded. Everything else is monitoring.
