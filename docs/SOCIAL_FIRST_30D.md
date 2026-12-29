# Bargain — 30-Day Social-First Experiment (owner-approved direction 2026-12-29)

> Context: SEO/organic in the generic deals vertical is a 12-24mo death march against
> RetailMeNot/Honey/Slickdeals. 13 consecutive weekly KPIs at $0. This experiment tests
> the ONE realistic bootstrap distribution channel: short-form deal video.
> Cost: $0. Owner gates: nothing publishes without owner approval (existing social gate).

## The bet

Deal/glitch/price-error content is natively viral on TikTok/Reels/Shorts — one of the few
verticals where a zero-follower account can hit 10k+ views on video #3. Monetize via
bio-link → deal landing pages with affiliate redirects.

## Niche (single, committed for 30 days)

**Home & kitchen gadgets under $50.** Reasoning: highest impulse-buy conversion, huge
TikTok deal-content audience, deep Amazon+Rakuten inventory, price errors are frequent
and visual. NOT electronics (low margin, savvy buyers), NOT fashion (size/return friction).

## Assets already in hand (verified 2026-12-29)

- Amazon Associates `bargain0ae-20` — US+CA tax interviews Complete, 0% CA withholding
- Rakuten — verified end-to-end, owner's ID in prod
- eBay EPN — owner-completed 2026-12-18
- Deal feed API live with real inventory; affiliate redirect infrastructure coded
- Owner-approval social gate already operational (`~/command-center/social-approvals.md`)

## Production pipeline (per portfolio structure: ClipStakes = creative engine)

1. **Daily selection (agent, Bargain side)**: scan deal feed for 5-10 items matching
   niche + discount ≥40% + price ≤$50 + in-stock. Rank by visual wow-factor.
2. **Video generation (ordered through ClipStakes)**: 3 repeatable formats, 15-30s each:
   - F1 "price shock": product shot → strikethrough price animation → reveal price
   - F2 "deal hunt": screen-record style scroll → zoom on the deal → price comparison
   - F3 "glitch alert": urgent-text format for price errors (highest viral ceiling)
   Voiceover per owner voiceover directive; captions on always.
3. **Approval (owner)**: batch-stage each day's videos into the existing social-approval
   surface; owner checks `[x]` — nothing auto-publishes.
4. **Posting**: TikTok + YouTube Shorts + IG Reels, 2-3/day, consistent times
   (11am / 6pm PT). Same video cross-posted — no per-platform editing in v1.

## Landing + monetization

- Bio link → `bargainhuntrs.com/deals/trending` (or per-deal page) — mobile-fast,
  affiliate redirect with click tracking (existing infra).
- Every video's featured deal must be live + in-stock at posting time; stale-deal
  check runs in the daily selection step.
- Newsletter capture as secondary conversion (owned audience hedge against
  platform algorithm risk).

## Measurement (weekly, in KPI_WEEKLY.md — extended columns)

- Videos posted / approved rate
- Views per platform (7-day rolling)
- Bio-link clicks (CTR from views — target >1%)
- Affiliate clicks out (target >30% of landing visits)
- **First commission $** — the experiment's reason for existing
- Newsletter signups

## Kill / keep criteria (decided at day 30, no moving goalposts)

- **KILL** (hibernate Bargain to maintenance, redeploy hours to Prime/Binky/Favestate):
  fewer than 50k cumulative views OR zero commission dollars after 30 days of
  consistent posting (≥60 videos published).
- **KEEP/SCALE**: first commission dollars AND ≥1 video over 10k views → double
  cadence, add second niche, apply missing affiliate networks (Awin sign-off unblocks).
- **PIVOT-EARLY signal** (checked day 14): if <10k cumulative views at 30+ videos,
  formats are wrong — one format reset allowed, clock keeps running.

## Hard constraints

- Amazon Associates clawback rule: account needs 3 qualifying sales in first 180 days
  or Amazon closes it — the experiment IS the rescue path for that account.
- Never post a deal that isn't actually buyable at the claimed price — one viral
  "fake deal" callout kills the account's credibility permanently.
- No engagement-bait lying ("they're giving these away" when they aren't) —
  platform ToS + FTC-adjacent honesty rules; #ad / affiliate disclosure in bio.
