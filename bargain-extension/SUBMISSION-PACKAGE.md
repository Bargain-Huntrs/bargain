# Chrome Web Store submission package — BargainHuntrs Lens v0.1.0
Everything the dev console asks for, pre-drafted. Upload zip: `bargainhuntrs-lens-0.1.0.zip` (in this dir).

## Store listing — copy/paste fields

**Name:** BargainHuntrs Lens — eBay Sold Comps for Flipping

**Summary (132 chars max):**
See what items actually sell for on eBay — sold comps, profit math, and flip confidence right on Walmart, Target & Best Buy pages.

**Description:**
BargainHuntrs Lens puts resale research directly on the product page — no more switching tabs to guess what something flips for.

While you browse Walmart, Target, or Best Buy, the Lens overlay shows:
• Sold-price comps — what buyers actually paid on eBay, not asking prices
• Profit math — estimated margin after fees and shipping, computed from the price on the page in front of you
• Flip confidence — a plain-language read on whether the deal is worth your capital

Everything is an estimate to speed up your research — always verify comps before you buy. We never promise profits; flipping carries risk and results depend on your own decisions.

Requires a free BargainHuntrs account (pairing takes one click). Part of bargainhuntrs.com — deals, coupons, and arbitrage tools for resellers.

**Category:** Shopping
**Language:** English

## Privacy practice answers (the console's data-use form)

- What data: product page content (title, price, URL) on supported retail sites; account credentials for pairing
- How used: solely to compute and display resale estimates — the extension's single purpose
- Not sold to third parties: YES (certify)
- Not used for purposes unrelated to single purpose: YES
- Not used to determine creditworthiness or lending: YES
- Privacy policy URL: https://bargainhuntrs.com/privacy

## Justifications (console free-text)

- **Host permission justification (walmart/target/bestbuy):** "The extension's single purpose is overlaying resale-price research on retail product pages. It reads the product title and price from the page the user is viewing and displays the estimate inline — no other data is accessed."
- **Remote code justification:** "No remote code. All logic ships in the package; the API supplies data only."
- **storage permission:** "Caches the account pairing token and per-page analysis results locally."

## Still needed (asset gaps)

- [x] screenshot-1 captured 1280×800 (Best Buy live page, connect-account state) — store-assets/screenshot-1-connect-state-1280x800.png. WANT 1-2 MORE: the money shot with real comps requires a paired account — capture post-registration in a paired session
- [x] small promo tile 440×280 — store-assets/promo-tile-440x280.png (programmatic composition, on-brand amber/navy, watermark-free)
- [ ] money-shot screenshots with REAL comps — BLOCKED on CompsAPI monthly quota (100/mo free tier exhausted 2026-12-29 during dropship scanning; resets Jan 1 UTC). Capture harness is built and verified end-to-end: /tmp/lens-shot/capture4.mjs — paired-account seeding works, overlay renders on live Best Buy pages. Either wait for reset or upgrade compsapi ($29/mo — shared infra with dropship pipeline, owner decision pending)
