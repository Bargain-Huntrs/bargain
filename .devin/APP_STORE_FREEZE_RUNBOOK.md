# BargainHuntrs — App Store Freeze Runbook (owner: Obdul Reid)

**Deadline context:** Apple's holiday freeze (App Store Connect lockdown) starts ~Dec 18-25, 2026.
Everything agent-doable has been pre-staged. This file is the owner's click-by-click for the
few steps Apple makes impossible to automate (they are website-only and need your login + 2SV).

**Time needed: ~10 minutes — and both Step 1 AND Step 2 are verified hard blockers (API-probed); nothing can submit until both are done** in one sitting at a Mac/browser.

---

## What is already done for you (verified 2026-12-04)

- App Store version **1.0.0** created, all metadata filled (description, keywords, URLs, copyright).
- Review contact + demo account `play.review.bargain@bargainhuntrs.com` set in Review Information —
  credentials live-probed against production (login 200, profile 200).
- Screenshots: 5 complete sets on both required iPhone display sizes (6.5" + 6.7"/6.9").
- All 175 territories configured for availability. Age rating set. `usesIdfa` = false.
- Review notes include the 3.1.1-compliant explanation (no external purchase flow in the iOS app).
- Binary: build **2** uploaded to App Store Connect 2026-12-04 09:51 PT (delivery
  `759ad8d6-2c4c-4cbb-afb9-957782c028b3`), validated by Apple within minutes, and
  **already attached** to version 1.0.0. It contains the reviewer-safe copy fixes.

---

## STEP 1 — Answer the App Privacy questionnaire (the ONLY hard blocker)

Apple does not expose this in any API. It must be answered once, in the browser:

1. Open **https://appstoreconnect.apple.com** and sign in (Apple ID for team `987B9KG4M7`, 2SV).
2. Click **Apps → BargainHuntrs** (app id `6838226982`).
3. In the left sidebar click **App Privacy**.
4. Click **Get Started** (or **Edit** if a draft exists).
5. **"Do you or your third-party partners collect data from this app?"** → **Yes, we collect data from this app**.
6. Tick these data types (this is what the app actually collects):

   | Category | Type | Why |
   |---|---|---|
   | Contact Info | **Email Address** | account signup/login |
   | Contact Info | **Phone Number** | optional profile/contact |
   | Identifiers | **User ID** | account id |
   | Identifiers | **Device ID** | push notification tokens |
   | Purchases | **Purchase History** | order/offer history records |
   | User Content | **Other User Content** | listings, photos, messages users post |

   (If a type shows sub-questions, pick the plain entry; do NOT tick anything under
   "Advertising Data" or precise location.)
7. Click **Next**. For EACH of the six types you ticked, answer the detail screens:
   - **Collected for:** tick **App Functionality** (and for Purchase History also
     **App Functionality** — no analytics/ads).
   - **Linked to the user:** **Yes**.
   - **Tracking:** **No** (nowhere is the answer "tracking" — the app does not track
     across apps/websites).
8. Final screen: **"Do you or your third-party partners use data to track users?"** → **No**.
9. Confirm the privacy policy URL is `https://bargainhuntrs.com/privacy` (it is pre-filled).
10. Click **Publish** (top right). Done with the hard part.

## STEP 2 — China mainland compliance declarations (2 minutes) — VERIFIED HARD BLOCKER

**Probe-verified 2026-12-04**: Apple's API returns `SECURITYASF395E` +
`AIGENERATEFD1DE` `NEW_APP_SUBMISSION_BLOCK` errors for this app — submission is
impossible until these two declarations are answered (or China is removed). This is
not optional. Easiest correct path for BargainHuntrs (which does not
offer regulated/generative-AI services in China):

1. Same app page → left sidebar **App Information** (under General).
2. Scroll to **China Mainland** compliance section (or look for the warning banner on the
   app overview page referencing the Security Assessment / AI declarations).
3. For **"Does your app provide internet information services requiring a security assessment
   filing in China mainland?"** → answer **No**.
4. For **"Does your app offer generative AI features in China mainland?"** → answer **No**.
5. Save. The `CANNOT_SELL` flag on the China territory clears within minutes-hours.

   *Alternative, if you prefer zero compliance surface:* in **Pricing and Availability** →
   **Availability** → edit territories → untick **China mainland** → Save. Both are acceptable;
   answering "No" keeps the market open.

## STEP 3 — Submit for review (usually NOTHING to do)

> **Automation handles this**: a watcher on the build Mac re-checks every 20 minutes for
> 10 days. The moment your Step-1 privacy publish lands, it attaches the review item and
> submits 1.0.0 for review by itself. If you see the version in **"Waiting for Review"** or
> **"In Review"**, it already happened — you're done. Manual fallback only if needed:

1. **Apps → BargainHuntrs → 1.0.0** (left sidebar, under iOS App).
2. Scroll to **Build** — confirm a build is selected (should be build 2+). If empty: click
   **+ / Select a build** → pick the newest → Done.
3. Scroll to **App Review Information** — confirm the demo account fields show
   `play.review.bargain@bargainhuntrs.com` (already filled).
4. Top right: click **Add for Review** → then **Submit for Review** → confirm the
   export-compliance / content-rights / advertising-identifier prompts:
   - Encryption: **No** exemptions needed beyond standard HTTPS (answer "No" / standard).
   - Advertising identifier: **No** (already pre-set).
5. Status flips to **Waiting for Review**. Typically 24-48h to first review action.

## If reviewers reject or ask questions

- They usually write in the Resolution Center (same version page). Forward anything confusing
  to the agent system (`.devin/OWNER_FLAGS.md`) — responses can mostly be drafted/answered for you.
- The demo account is a real production account; reviewers CAN log in. Do not change its password.

## Freeze-feasibility verdict

**Feasible but tight.** Build 2 binary + metadata + territories + screenshots are all staged as of
Dec 4. The only hard gates are Step 1 (5 min, browser-only) and Step 2 (2 min). If both are done
by ~Dec 10, review completion before the Dec 18 freeze is realistic (typical review 24-48h,
plus one possible rejection round-trip).
