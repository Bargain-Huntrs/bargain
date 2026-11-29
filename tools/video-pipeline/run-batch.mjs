// run-batch.mjs — THIN CLIENT for the ClipStakes video engine.
//
// ARCHITECTURE (OWNER DECISION 2026-11-28, binding): the complete video
// creation engine lives in ClipStakes; Bargain consumes it via the
// clipstakes-api /video/jobs endpoints. This script only:
//   1. harvests the read-only public deal snapshot (Bargain-coupled, stays here)
//   2. maps the snapshot to deal-of-the-day template params (lib/params.mjs)
//   3. submits the job to the ClipStakes API (POST /video/jobs, project=bargain)
//   4. polls until the opsbox render worker finishes (status pending_approval)
//   5. writes the local approval manifest with the artifact URLs
//
// NOTHING renders locally. NOTHING posts — distribution stays hard-disabled
// in the engine and in distribute/; the owner approval gate is binding.
//
// Usage: node run-batch.mjs [--batch 2026-11-29] [--no-wait] [--poll-only]
// Auth:  VIDEO_ENGINE_API_KEY env or .env beside this file (x-internal-key).

import fs from 'fs';
import path from 'path';
import { execFileSync } from 'child_process';
import { fileURLToPath } from 'url';
import { dealOfTheDayParams } from './lib/params.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CFG = JSON.parse(fs.readFileSync(path.join(HERE, 'config.json'), 'utf8'));

// tiny .env loader
try {
  for (const line of fs.readFileSync(path.join(HERE, '.env'), 'utf8').split('\n')) {
    const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)\s*$/);
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
} catch {}

const API = process.env.VIDEO_ENGINE_URL || 'https://api.clipstakes.com';
const KEY = process.env.VIDEO_ENGINE_API_KEY;

function arg(flag, dflt) {
  const i = process.argv.indexOf(flag);
  return i > -1 ? process.argv[i + 1] : dflt;
}
const has = (flag) => process.argv.includes(flag);
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function api(p, method = 'GET', body) {
  const r = await fetch(`${API}${p}`, {
    method,
    headers: { 'Content-Type': 'application/json', 'x-internal-key': KEY },
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(`${method} ${p} → ${r.status} ${JSON.stringify(j).slice(0, 180)}`);
  return j;
}


function money(v) {
  const n = Number(v) || 0;
  return `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function captionDraftFor(j) {
  if (j.captionDraft) return j.captionDraft;
  const p = j.params || {};
  if (!p.title || !p.wasPrice || !p.dealPrice) return '(available in the engine job pack)';
  const short = p.shortTitle || String(p.title).slice(0, 58);
  const retailer = String(p.retailer || 'online retailer').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  const disclosure = p.disclosure || 'Deals may earn us a commission';
  return `${p.discountPercent}% off: ${short} — was ${money(p.wasPrice)}, now ${money(p.dealPrice)} at ${retailer}. Check the live price at bargainhuntrs.com. ${disclosure}.`;
}

function artifactBase() {
  return 'https://ulzdaghzpuenqrorxfse.supabase.co/storage/v1/object/public/video-drafts';
}

function writeManifest(batchDir, batch, jobs, snap) {
  let md = `# Video batch ${batch} — APPROVAL REQUIRED BEFORE ANY POSTING

Generated: ${new Date().toISOString()}
Data snapshot: see snapshot.json (read-only public production feed, generated ${snap?.generated_at || 'unknown'})
Engine: ClipStakes video engine via api.clipstakes.com (jobs.json has the job ids)

**Nothing posts automatically — ever.** To approve a video for posting, edit this file.
Even when marked APPROVED, posting requires credentials that do not exist yet AND a
manual run of the distribute module (currently all platforms disabled, hard gate).

`;
  for (const j of jobs) {
    const video = j.artifact_url || (j.artifact_path ? `${artifactBase()}/${j.artifact_path}` : '(not rendered)');
    const thumb = j.thumb_url || (j.thumb_path ? `${artifactBase()}/${j.thumb_path}` : '(not rendered)');
    md += `### ${j.template} — job ${j.id}
- status: ${j.status}
- video: ${video}
- thumbnail: ${thumb}
${j.error ? `- error: ${j.error}\n` : ''}- caption draft: ${captionDraftFor(j)}
- hashtags: ${(j.hashtags || j.params?.hashtags || []).join(' ')}

- [ ] APPROVED
- [ ] REJECTED

---
`;
  }
  fs.writeFileSync(path.join(batchDir, 'manifest.md'), md);
}

async function pollJobs(jobs) {
  console.log('== 3. waiting for render worker (opsbox polls every 30s)…');
  const deadline = Date.now() + 20 * 60e3;
  const done = new Set();
  while (Date.now() < deadline && done.size < jobs.length) {
    await sleep(20000);
    for (const j of jobs) {
      if (done.has(j.id)) continue;
      const { job } = await api(`/video/jobs/${j.id}`);
      Object.assign(j, job);
      if (['pending_approval', 'failed', 'done', 'approved'].includes(job.status)) {
        done.add(j.id);
        console.log(`   ${j.template}: ${job.status}${job.error ? ' — ' + job.error : ''}`);
      }
    }
    process.stdout.write('.');
  }
  process.stdout.write('\n');
  return jobs;
}

async function main() {
  if (!KEY) { console.error('VIDEO_ENGINE_API_KEY required (env or .env)'); process.exit(1); }
  const batch = arg('--batch', new Date().toISOString().slice(0, 10));
  const batchDir = path.join(HERE, 'queue', batch);
  fs.mkdirSync(batchDir, { recursive: true });
  const jobsFile = path.join(batchDir, 'jobs.json');
  const snapFile = path.join(batchDir, 'snapshot.json');
  let jobs = [];
  let snap = null;

  if (has('--poll-only')) {
    jobs = JSON.parse(fs.readFileSync(jobsFile, 'utf8'));
    try { snap = JSON.parse(fs.readFileSync(snapFile, 'utf8')); } catch {}
  } else {
    console.log('== 1. harvest read-only public deal snapshot');
    execFileSync('node', [path.join(HERE, 'lib', 'harvest-data.mjs'), '--out', snapFile], { stdio: 'inherit' });
    snap = JSON.parse(fs.readFileSync(snapFile, 'utf8'));
    if (!snap.selectedDeal) throw new Error('no usable deal in snapshot — refusing to invent a deal');

    console.log('== 2. submit deal-of-the-day job to ClipStakes video engine');
    const submission = dealOfTheDayParams(snap, CFG);
    const res = await api('/video/jobs', 'POST', {
      project: 'bargain', template: submission.template, params: submission.params, batch,
    });
    console.log(`   submitted ${submission.template} → job ${res.job.id}`);
    jobs = [{ ...res.job, template: submission.template, params: submission.params }];
    fs.writeFileSync(jobsFile, JSON.stringify(jobs, null, 2));

    if (has('--no-wait')) {
      console.log('== 3. not waiting (--no-wait) — poll later with: node run-batch.mjs --batch ' + batch + ' --poll-only');
      return;
    }
  }

  await pollJobs(jobs);
  fs.writeFileSync(jobsFile, JSON.stringify(jobs, null, 2));

  console.log('== 4. manifest');
  writeManifest(batchDir, batch, jobs, snap);
  console.log('manifest written:', path.join(batchDir, 'manifest.md'));
  console.log(`\nBATCH ${batch} SUBMITTED — awaiting owner approval. NOTHING WILL POST.`);
}

main().catch(e => { console.error(e.message); process.exit(1); });
