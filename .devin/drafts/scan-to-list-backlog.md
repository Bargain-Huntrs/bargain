# Scan-to-List — Product Backlog Capture (owner-approved direction, 2026-12-19)

**Status:** direction approved, spec deferred until Lens ships + real flippers validate the core loop.
**Sequencing rule (owner-agreed):** do NOT build before Lens has real users — tooling for an audience that hasn't arrived is the fleet's documented failure pattern.

## The product thesis
Complete the flipper pipeline: Lens evaluates in-aisle → barcode scan captures → comps-priced listing drafts → multi-platform publish → quantity ledger. Analysis + listing combined is the open segment: incumbents are split between analysis-without-listing (SellerAmp, Amazon-centric) and crosslisting-without-analysis (List Perfectly/Vendoo, $25-45/mo). Our comps data (real accepted-offer prices via CompsAPI) is better pricing intelligence than anything in the crosslister segment.

## The flow
1. **Scan** — phone camera scans barcode in-store (bargain-mobile, Expo). UPC lookup → product data + Lens comps → instant verdict + pre-built draft: optimized title, comps-suggested price, description template
2. **Queue** — scans accumulate as cloud draft listings with quantity; flipper builds 20 drafts in the aisle
3. **Publish** — eBay direct via API (fully automatic); FB/OfferUp via extension form-fill (user clicks publish — human-in-loop keeps ToS risk lower)
4. **Quantity ledger** — simple inventory truth at first; real-time cross-platform sync (auto-delist on sale) is Sellbrite-grade complexity — v3 problem, explicitly out of early scope

## Channel map (owner-reviewed 2026-12-19)
| Priority | Channel | Mechanism | Notes |
|---|---|---|---|
| v1 | eBay | Sell/Inventory API — fully automatic | Production keys already exist (Pure Profitz app); flipper volume lives here |
| v1 | FB Marketplace | extension auto-fill of real listing form | NO public API exists — the List Perfectly industry trick; MV3 adapter machinery already proven in Lens |
| v1 | OfferUp | extension form-fill | same — no API |
| v2 | Mercari, Poshmark | extension form-fill | same pattern, cheap coverage expansion |
| v3 | Amazon SP-API | catalog/ASIN matching (best scan fit technically) | heavyweight: Pro seller $39.99/mo, brand/category gating, SP-API vetting, SellerAmp owns the segment — the wedge is pipeline graduation, not head-on |
| never | Walmart Marketplace | — | wrong side of the aisle: sourcing ground (Lens), not a channel. Brutal seller enforcement, no flipper volume |
| defer | Shopify | Admin API per-shop | different audience (own-storefront sellers), not marketplace flippers |

## Architectural head starts (why this is cheaper than it looks)
- Lens MV3 extension: per-site adapter machinery = the exact pattern form-fill publishing needs
- bargain-mobile Expo app: scan surface already exists
- CompsAPI integration: pricing intelligence already validated and wired
- eBay production keys + EPN: minted and tested
- Backend pairing auth (scoped rotating extension tokens): already built for Lens

## Validation gate before building
- Lens live in Chrome Web Store + real flipper usage
- 5-10 beta flippers interviewable about current listing workflow pain
- Kill criteria: if Lens users don't ask "now how do I list it" unprompted, the thesis needs re-examination
