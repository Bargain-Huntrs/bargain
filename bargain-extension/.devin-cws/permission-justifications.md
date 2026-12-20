# Chrome Web Store — Permission Justifications (paste-ready)

Extension: **BargainHuntrs Lens — eBay Sold Comps for Flipping** v0.1.0 (manifest MV3)
Prepared: 2026-12-20 — staged for owner review; NOT yet entered in the console.

Note: this extension requests only ONE permission (`storage`) plus narrowly-scoped
host permissions. It does NOT request `<all_urls>`, `tabs`, `activeTab`, cookies,
or any broad host access — the content script matches only the three retail sites
it supports.

## Justification: `storage` permission

> BargainHuntrs Lens uses chrome.storage.local for exactly two things: (1) the user's
> own BargainHuntrs sign-in session tokens, so the user stays signed in between browser
> sessions, and (2) the user's per-product search-query corrections, remembered locally
> so repeated lookups of the same product use the query the user verified. Nothing in
> storage is transmitted anywhere except to the BargainHuntrs API the user signed into,
> and all stored data is erased when the user signs out or uninstalls the extension.

## Justification: host permission `https://api.bargainhuntrs.com/*`

> This is the BargainHuntrs backend API and is required for every core function of the
> extension: authenticating the user, pairing the extension with the user's account,
> and retrieving the sold-price comparables and profit estimates that the extension
> displays. The extension sends the product details of the item the user is actively
> viewing (title, price, product identifiers) to this API only when the user is signed
> in and viewing a supported product page. No data is sent to any other third party.

## Justification: host permissions + content-script matches for
## `https://www.walmart.com/*`, `https://www.target.com/*`, `https://www.bestbuy.com/*`

> The extension's sole purpose is to display sold-price comparables and profit
> estimates as an overlay on retail product pages. Walmart, Target, and Best Buy are
> the three supported retailers, and access is limited to exactly those three domains
> — nothing broader is requested or needed. On these sites the content script reads
> only the product information visible on the page the user is viewing (item title,
> listed price, and product identifiers such as UPC or model number) in order to look
> up corresponding sold listings. It collects no browsing history, no keystrokes, no
> form data, no personal information, and it never issues requests to the retailer
> on the user's behalf. The overlay renders inside a shadow-DOM panel and does not
> modify the retailer's page content or functionality.

## Remote code / data-handling notes for the form

- **No remote-hosted code:** all JavaScript ships inside the package (bundled with
  esbuild, no remote imports, no eval). The API returns JSON data only.
- **Privacy policy URL:** https://www.bargainhuntrs.com/privacy (live, HTTP 200 —
  see privacy-policy-notes.md in this folder for the extension-coverage gap that
  must be closed before submission).
- **Data usage:** authentication credentials and product-lookup requests go only to
  the user's own BargainHuntrs account. Lookup data is used to return sold-price
  comparables. No data is sold or shared with third parties beyond the affiliate
  attribution disclosed in the privacy policy. eBay outbound links carry eBay
  Partner Network affiliate parameters, disclosed in the extension UI and the
  privacy policy.
- **Single purpose:** the extension does one thing — show sold-price comps and
  profit math on supported retail product pages for signed-in BargainHuntrs users.
- **No income promises:** the extension presents estimates clearly labeled as
  estimates; all copy in the listing avoids guaranteed-profit claims.
