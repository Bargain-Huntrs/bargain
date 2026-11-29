// distribute/index.mjs — posting module. HARD GATE: DISABLED by design.
//
// Owner directive: generation is automated, publishing is NEVER automatic.
// This module does nothing unless ALL of the following are true:
//   1. config.json publishing.ENABLED === true           (master switch — currently false)
//   2. config.json publishing.<platform>.enabled === true
//   3. the batch manifest marks this item  - [x] APPROVED by the owner
//   4. credentials exist in ~/.devin-vault for the platform
//
// Even then it is run MANUALLY:  node distribute/index.mjs --batch 2026-11-29
// There is no cron, no webhook, no automation path that calls this module.
//
// TODO before any of this can run — credentials (exact steps in ../README.md):
//   youtube:  Google Cloud project + YouTube Data API v3 + OAuth client -> vault key "youtube-bargain"
//   tiktok:   TikTok developer app, Content Posting API approval required -> vault key "tiktok-bargain"
//   meta:     Meta app + FB Page + IG business acct, pages_manage_posts + instagram_content_publish -> "meta-bargain"
//   linkedin: LinkedIn app with w_member_social -> "linkedin-bargain"

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CFG = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'config.json'), 'utf8'));

function parseManifest(batchDir) {
  // manifest.md format: lines like:
  //   ### script-weekly-market-report
  //   - [x] APPROVED   /   - [ ] APPROVED   /   - [x] REJECTED
  const file = path.join(batchDir, 'manifest.md');
  if (!fs.existsSync(file)) return {};
  const out = {};
  let cur = null;
  for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
    const h = line.match(/^###\s+(.+)/);
    if (h) { cur = h[1].trim(); out[cur] = { approved: false, rejected: false }; continue; }
    if (!cur) continue;
    if (/-\s*\[x\]\s*APPROVED/i.test(line)) out[cur].approved = true;
    if (/-\s*\[x\]\s*REJECTED/i.test(line)) out[cur].rejected = true;
  }
  return out;
}

const PLATFORMS = {
  youtube: {
    async upload(videoPath, meta, creds) {
      // TODO: implement YouTube Data API v3 videos.insert (resumable upload)
      // scope: https://www.googleapis.com/auth/youtube.upload
      // creds: { client_id, client_secret, refresh_token }
      throw new Error('youtube upload not implemented — see README TODO');
    },
  },
  tiktok: {
    async upload(videoPath, meta, creds) {
      // TODO: implement TikTok Content Posting API (FILE_UPLOAD source)
      // requires approved developer app; unaudited apps can only post to private/SELF_ONLY
      throw new Error('tiktok upload not implemented — see README TODO');
    },
  },
  meta: {
    async upload(videoPath, meta, creds) {
      // TODO: implement Meta Graph video upload for FB Page + IG Reels
      // IG: ig-user/media + media_publish with media_type=REELS
      throw new Error('meta upload not implemented — see README TODO');
    },
  },
  linkedin: {
    async upload(videoPath, meta, creds) {
      // TODO: implement LinkedIn video upload (assets API + ugcPosts)
      throw new Error('linkedin upload not implemented — see README TODO');
    },
  },
};

function main() {
  if (!CFG.publishing.ENABLED) {
    console.log('DISTRIBUTION DISABLED — publishing.ENABLED is false in config.json.');
    console.log('This is the owner-mandated hard gate. Nothing will ever post automatically.');
    console.log('See tools/video-pipeline/README.md for what is required before enabling.');
    process.exit(0);
  }
  const batchIdx = process.argv.indexOf('--batch');
  if (batchIdx === -1) { console.error('need --batch <id>'); process.exit(1); }
  const batchDir = path.join(HERE, '..', 'queue', process.argv[batchIdx + 1]);
  const manifest = parseManifest(batchDir);
  console.log('manifest state:', JSON.stringify(manifest, null, 2));
  // (intentionally no further wiring — implementation is a TODO behind creds)
  console.log('No platform implementations exist yet. Structure only.');
}

main();
