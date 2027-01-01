# Chrome Web Store Submission — Owner Click-by-Click Checklist

Extension: **BargainHuntrs Lens — eBay Sold Comps for Flipping** v0.1.0
Staged: 2026-12-20. Everything paste-ready in this folder. Estimated console time: 15–20 min.

## Pre-submit gates (1 item — read first)

1. ~~Privacy policy extension section~~ — **DONE 2026-12-31**: the live policy at
   https://www.bargainhuntrs.com/privacy covers the Lens extension AND the
   marketplace data practices (verified in prod HTML: extension, Lens, shipping
   address, marketplace sections all present).
2. **Owner media review** — look at the screenshots + promo tile in this folder
   before uploading (per your generated-media rule). Anything "trash" gets iterated.

## One-time decision point: the $5 developer fee

- Chrome Web Store requires a **one-time $5 developer-registration fee** per
  developer account (not per extension).
- If the Favestate extension was published under myfavestate@gmail.com, that
  account already paid — but this extension should probably go under the
  **Bargain4huntrs@gmail.com** Google account for brand separation (same pattern
  as the Cloudflare accounts). Whichever account you use: if it's its first
  extension, the console will prompt for the $5 payment during registration.
  **This is your decision point** — pay it once and the account is a publisher forever.
- Sign up / sign in at: https://chrome.google.com/webstore/devconsole

## Console sequence

1. Go to https://chrome.google.com/webstore/devconsole — sign in with the chosen
   Google account. Pay the $5 if prompted (one time).
2. Click **New Item** (top right).
3. Upload `bargainhuntrs-lens-v0.1.0.zip` from this folder. Wait for the upload
   to validate (should pass clean — MV3, single narrow permission).
4. **Store listing tab** — paste from `store-listing.md`:
   - Name / Summary / Description / Category = **Shopping** / Language = English
5. **Graphic assets** (same tab):
   - Upload at least one screenshot 1280×800. PRIMARY:
     `screenshot-2-moneyshot-comps-bestbuy-1280x800.png` — captured 2027-01-01 on a
     live Best Buy AirPods page with REAL sold comps: score 41 WEAK/SKIP verdict,
     median sell $55.84, full cost anatomy, and the request-this-product stepper
     visible. The honest red verdict IS the pitch — every other tool shills green.
     Additional: `screenshot-overlay-walmart-1280x800.png`,
     `screenshot-onboarding-1280x800.png`.
   - Small promo tile 440×280 (optional but recommended): `promo-tile-440x280.png`
   - Store icon: it pulls from the package's 128×128 icon automatically.
6. **Privacy practices tab:**
   - Single purpose description — paste the "Single purpose" line from
     `permission-justifications.md` bottom section.
   - Permission justifications — paste each section from
     `permission-justifications.md` into its matching field (`storage`, each host
     permission group).
   - Data usage certification: the extension handles **authentication/personal
     info (email)** only — certify per the data-handling notes in the justifications
     doc. It does NOT collect browsing history, so do not declare it.
   - Privacy policy URL: `https://www.bargainhuntrs.com/privacy`
   - Remote code: certify NO remote-hosted code (verified — all JS bundled).
7. **Distribution tab:** visibility = Public, regions = all (or your call).
8. **Submit for review.** Typical review time: a few days; narrow-permission
   extensions often clear faster.

## Post-submit

- Review status lands in the dev console + email to the publisher account.
- When live, grab the public listing URL and update:
  - the extension onboarding "rate us" links (future version)
  - bargainhuntrs.com/extension landing page
- File the version bump (0.1.1+) zip process the same way — `node build.mjs` in
  bargain-extension, zip `dist/`.

## What is verified already (agent-side)

- [x] Production zip built from clean `node build.mjs`, contents verified:
      15 files, dist-only — no node_modules, no src, no .devin, no .DS_Store,
      no AppleDouble files
- [x] No secrets in the bundle (scanned for sk_live/API keys/Telnyx/Supabase
      tokens — clean; eBay EPN campid present but that's public affiliate
      attribution by design)
- [x] Manifest MV3 valid structure: name/version/description/icons/background
      service worker/content scripts/popup all present in zip
- [x] Icons 16/48/128 present and valid PNGs
- [x] Permission surface is minimal: `storage` + 4 narrow host permissions.
      No `<all_urls>`, no tabs/activeTab/cookies
- [x] Privacy URL live (200) — extension coverage gap documented above
- [x] Justifications + listing copy paste-ready
- [x] Promo tile 440×280 composed from brand assets (dark brand palette,
      programmatic text — no mangled letterforms)
- [x] Screenshots captured via Brave-only automation (fresh temp profile,
      never the live profile; throwaway test account created AND DELETED after
      capture — verified HTTP 200 on DELETE /auth/me)
- [ ] OWNER: media review + privacy approval + console submission
