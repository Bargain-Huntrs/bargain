# Privacy Policy — Extension Coverage Gap (action needed before submit)

**URL status:** https://www.bargainhuntrs.com/privacy — LIVE, HTTP 200 (redirects
bargainhuntrs.com → www.bargainhuntrs.com, fine for the console field).
Last updated stamp on the page: December 18, 2026.

**Gap:** the word "extension" appears NOWHERE in the current policy (verified
2026-12-20 by full-text scan). The policy covers account info, watchlist data,
usage data, payments, SMS — but nothing about the Lens extension's specific
data practices. Chrome Web Store reviewers increasingly check that the privacy
policy covers what the extension actually does, and the "data usage"
certification in the console must match the policy.

## What the extension actually does (ground truth for the policy writer)

1. Reads product data (title, price, UPC/GTIN/MPN/model, canonical URL) from
   Walmart/Target/Best Buy product pages the user is actively viewing —
   ONLY those three domains, no other browsing data.
2. Sends that product data to api.bargainhuntrs.com when (and only when) the
   user is signed in, to retrieve sold-price comparables. Analyses can be saved
   to the user's account at the user's choice.
3. Stores auth tokens + per-product query corrections in chrome.storage.local
   (on-device only).
4. Outbound eBay links in the panel carry eBay Partner Network affiliate
   parameters (campid 5339286971) — clicks may earn the service a commission.
5. Collects NO browsing history, keystrokes, form data, or data from any
   non-supported site. No data is sold.

## Precisely what's needed

Add a section to the privacy policy along these lines (draft — owner/legal
review before publishing):

> **Browser extension (BargainHuntrs Lens).** If you install our optional
> browser extension and sign in, the extension reads product details (item
> title, listed price, and product identifiers such as UPC or model number)
> from product pages you view on supported retail sites (currently
> walmart.com, target.com, and bestbuy.com) and sends them to our API to
> retrieve sold-price comparables you request. Analyses you choose to save are
> stored in your account. The extension does not collect your browsing history,
> keystrokes, or form entries, does not read pages on any other sites, and
> does nothing while you are signed out. Links to eBay shown by the extension
> include affiliate parameters, and we may earn a commission on qualifying
> purchases, as described in the Cookies and tracking / affiliate sections.

**Who can do it:** agent-doable (bargain-web privacy page edit + deploy) but
it is an external-facing legal-text change → per owner-approval gate it needs
the owner's yes, OR the owner can approve this draft as-is and any agent can
ship it. Filed in the checklist as a pre-submit gate.
