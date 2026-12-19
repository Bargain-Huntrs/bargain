

## Account recon — verified 2026-12-19 (updates assumptions above)

1. **Marketing SMS has never sent a single message.** Production `.env` carries only
   `TELNYX_API_KEY` + `TELNYX_VERIFY_PROFILE_ID` — no `TELNYX_FROM_NUMBER`, no
   messaging profile. `send_plain_sms` no-ops and the settings toggle correctly 503s.
   There is zero compliance debt; everything is forward-only setup.
2. **Mixed-traffic concern resolved by architecture**: OTP verification already rides
   Telnyx Verify's own managed route (separate profile). The 10DLC campaign number
   will carry marketing traffic only — the clean separation carriers want, for free.
3. **Exact filing endpoints verified against Telnyx docs:**
   - `POST /v2/10dlc/brand` — $4 non-refundable per brand, entityType `PRIVATE_PROFIT`,
     vertical: use `RETAIL` (verify enum at filing time)
   - Brand vetting: 1–7 business days, determines throughput trust score
   - `POST /v2/10dlc/campaignBuilder` — fields: brandId, usecase (`MARKETING` —
     verify enum), description, sample1, sample2, messageFlow, helpMessage,
     optoutMessage, termsAndConditions: true
   - Then assign phone number(s) to the campaign
4. **Telnyx account currently holds 3 active numbers** (+13074295770, +13076551586,
   +13072418449) each on distinct messaging profiles — likely shared across portfolio
   apps. Filing step must either dedicate one existing number to Bargain marketing or
   order a new one (~$1/mo) — cleaner separation, recommended.
5. Note: the Telnyx account is portfolio-shared, so brand registration is per-entity:
   file under Reid Family Estates, LLC ONLY if no existing brand covers it — check
   for existing brands at filing time before paying the $4.

## Execution sequence when owner supplies EIN

1. Check existing brands (avoid duplicate $4) → create brand if needed
2. Wait for vetting (1–7 days — async, no blocking)
3. Create campaign with the drafted description/samples/messageFlow
4. Order or dedicate number → assign to campaign → set `TELNYX_FROM_NUMBER` +
   `TELNYX_MESSAGING_PROFILE_ID` in prod env → pm2 restart
5. Live-verify: enable SMS on a test account, fire one test alert, confirm delivery
