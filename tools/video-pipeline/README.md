# Bargain Video Pipeline — THIN CLIENT (client-server split)

**ARCHITECTURE (owner decision 2026-11-28, binding):** the complete video
creation engine lives in **ClipStakes** (`tools/video-engine/` in the
ClipStakes repo), served through the clipstakes-api `/video/jobs` endpoints.
Bargain consumes it as a thin client:

- **Stays here (Bargain-coupled):** `lib/harvest-data.mjs` (read-only public
  deal-feed snapshot), `lib/params.mjs` (snapshot → `deal-of-the-day` template
  params), `run-batch.mjs` (orchestrator: harvest → submit job → poll → manifest).
- **Server-side truth (ClipStakes):** template/copy generation, edge-tts
  voiceover, PIL frame rendering, ffmpeg composition, storage upload, and the
  approval queue. Nothing renders locally.

Auth: `VIDEO_ENGINE_API_KEY` in `.env` beside this file (gitignored) — the
shared internal key documented in the ClipStakes engine README
(`tools/video-engine/README.md`, vault key `video-engine-api`). Never commit it.

## Generate a batch

```bash
cd tools/video-pipeline
node run-batch.mjs --batch 2026-11-29          # harvest + submit + poll + manifest
node run-batch.mjs --batch 2026-11-29 --no-wait   # submit only
node run-batch.mjs --batch 2026-11-29 --poll-only # refresh an existing batch
```

Output per batch in `queue/<batch>/`:

- `snapshot.json` — the raw read-only deal-feed evidence (audit trail for
  every price/discount/date used)
- `jobs.json` — ClipStakes engine job ids, statuses, artifact paths/URLs
- `manifest.md` — the approval queue (see below)

The mp4 + thumbnail are rendered by the opsbox `clipstakes-video-worker` and
stored in the public Supabase `video-drafts` bucket. Jobs normally finish in
~1–2 minutes after the worker polls them.

## Data source and selection

`lib/harvest-data.mjs` performs exactly one read-only production request:
`GET https://api.bargainhuntrs.com/api/v1/arbitrage/deals/public?limit=120` —
the same public deals feed used by the web app. It never authenticates and
never mutates anything.

Candidate rules are deliberately conservative:

- image present and not a placeholder
- `was price` (`historical_avg`, falling back to `sell_price`) is above the
  current `buy_price`
- 20–92% off
- obvious scraper artifacts, placeholder/test rows, business-account-only
  rows, and extreme "$1 laptop"-type rows excluded
- near-duplicate product titles deduped
- ranking weighs discount depth, tier quality, major-retailer trust, recency,
  and absolute savings

The selected row is still only a **draft** until the owner approves it.

## Approval gate (HARD — owner directive)

1. After a batch runs, `queue/<batch>/manifest.md` lists every video with
   `- [ ] APPROVED` / `- [ ] REJECTED` checkboxes.
2. Owner previews the mp4 URL in the manifest and edits the manifest — marks
   exactly one box per video.
3. The batch is also noted in `.devin/AGENT_STATE.md` so it surfaces in the
   owner's command center.
4. Only items marked `[x] APPROVED` are eligible for posting, and posting
   itself is manual (`node distribute/index.mjs --batch <id>`) once — and only
   once — credentials exist and config flags are deliberately flipped.

`distribute/index.mjs` currently exits immediately: `publishing.ENABLED=false`.
There is no cron, no webhook, no automation path to it. **Nothing posts.**

## Cost

**$0 marginal cost per video.** edge-tts is free, rendering uses the existing
opsbox worker, storage uses the existing Supabase project. No paid services.
