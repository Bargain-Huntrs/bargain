// harvest-data.mjs — read-only deal snapshot for the video thin client.
//
// Data source: Bargain's PUBLIC production deals endpoint (the same read-only
// feed the web app uses). GET only — no auth, no mutations, no admin surfaces.
// The snapshot preserves the raw candidate fields needed to audit every number
// that ends up in the video.
//
// Usage: node lib/harvest-data.mjs [--out snapshot.json] [--limit 120]

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CFG = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'config.json'), 'utf8'));

function arg(flag, dflt) {
  const i = process.argv.indexOf(flag);
  return i > -1 ? process.argv[i + 1] : dflt;
}
const n = (v) => Number.isFinite(Number(v)) ? Number(v) : 0;
const hoursOld = (iso) => Math.max(0, (Date.now() - new Date(iso).getTime()) / 36e5);

export function cleanTitle(t) {
  const out = String(t || '')
    .replace(/^(sold? ?out quickly!|will sell out!|selling fast!|hurry!)\s*/i, '')
    .replace(/\s*\(newest model\)/ig, '')
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim();
  if (out.length <= 120) return out.replace(/[\s,;:\-–—|]+$/, '');
  return out.slice(0, 117).replace(/\s+\S{0,12}$/, '').replace(/[\s,;:\-–—|]+$/, '') || out.slice(0, 117);
}

export function discountPct(d) {
  const was = n(d.historical_avg || d.sell_price);
  const now = n(d.buy_price);
  return was > 0 && now > 0 && now < was ? Math.round((1 - now / was) * 100) : 0;
}

const JUNK_TITLE_RE = /(dummy|test item|price difference|price adjustment|shipping fee|handling fee|service fee|gift ?wr?ap|placeholder|sample item|amazon business only)/i;

export function usableDeal(d) {
  const was = n(d.historical_avg || d.sell_price);
  const now = n(d.buy_price);
  const pct = discountPct(d);
  if (!d || !d.id || !d.title || JUNK_TITLE_RE.test(d.title)) return false;
  if (!d.image_url || /placeholder|transparent|blank/i.test(d.image_url)) return false;
  if (!(was > 0 && now > 0 && now < was)) return false;
  if (pct < 20) return false;
  // Extreme "$1 laptop"-type rows are usually marketplace/business-account
  // artifacts rather than consumer-actionable deals; owner can still approve
  // a glitch manually, but they do not win the automatic daily pick.
  if (now <= 5 && was >= 100) return false;
  if (pct > 92) return false;
  return true;
}

function scoreDeal(d) {
  const pct = discountPct(d);
  const age = hoursOld(d.detected_at || d.created_at || 0);
  const tier = String(d.deal_tier || '').toLowerCase();
  const tierScore = { clearance: 18, coupon: 16, arbitrage: 8, glitch: 3 }[tier] ?? 10;
  const credibleDiscount = pct <= 55 ? 22 : pct <= 75 ? 15 : pct <= 85 ? 7 : -15;
  const retailerKey = String(d.retailer || '').toLowerCase().replace(/[\s-]+/g, '_');
  const retailerScore = {
    amazon: 20, walmart: 19, target: 18, best_buy: 18, bestbuy: 18,
    home_depot: 17, homedepot: 17, lowes: 17, costco: 17, kohls: 14,
  }[retailerKey] ?? 0;
  const recency = Math.max(0, 42 - age) * 1.15;
  const savings = Math.max(0, n(d.historical_avg || d.sell_price) - n(d.buy_price));
  const savingsScore = Math.min(18, Math.log10(savings + 1) * 7);
  return pct + tierScore + credibleDiscount + retailerScore + recency + savingsScore;
}

function compactDeal(d) {
  const was = n(d.historical_avg || d.sell_price);
  const now = n(d.buy_price);
  return {
    id: d.id,
    asin: d.asin,
    title: cleanTitle(d.title),
    image_url: d.image_url,
    buy_url: d.buy_url,
    buy_price: now,
    was_price: was,
    historical_avg: n(d.historical_avg),
    sell_price: n(d.sell_price),
    savings_amount: Math.round((was - now) * 100) / 100,
    discount_percent: discountPct(d),
    deal_tier: d.deal_tier,
    retailer: d.retailer,
    deal_source: d.deal_source,
    net_profit: n(d.net_profit),
    roi: d.roi == null ? null : n(d.roi),
    category: d.category,
    niche: d.niche,
    detected_at: d.detected_at,
    score: Math.round(scoreDeal(d) * 10) / 10,
  };
}

export async function fetchSnapshot(limit = 120) {
  const url = CFG.dealsApi.publicDealsUrl.replace(/limit=\d+/, `limit=${limit}`);
  const res = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': 'bargain-video-pipeline/1.0' } });
  if (!res.ok) throw new Error(`public deals feed → ${res.status}`);
  const rows = await res.json();
  const seen = new Set();
  const candidates = [];
  for (const row of Array.isArray(rows) ? rows : []) {
    if (!usableDeal(row)) continue;
    const key = cleanTitle(row.title).toLowerCase().replace(/\W+/g, '').slice(0, 42);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    candidates.push(row);
  }
  candidates.sort((a, b) => scoreDeal(b) - scoreDeal(a));
  const compact = candidates.map(compactDeal);
  return {
    generated_at: new Date().toISOString(),
    source_url: url,
    raw_count: Array.isArray(rows) ? rows.length : 0,
    usable_count: compact.length,
    selection_rules: {
      endpoint: 'GET /api/v1/arbitrage/deals/public (same public feed as bargain-web)',
      filters: 'active/profitable rows from API + image present + wasPrice>dealPrice + 20-92% off + junk/business-only artifacts excluded + title dedupe',
      ranking: 'discount + deal-tier quality + major-retailer trust + recency + savings amount; read-only scoring only',
    },
    selectedDeal: compact[0] || null,
    topCandidates: compact.slice(0, 10),
  };
}

if (process.argv[1] && process.argv[1].endsWith('harvest-data.mjs')) {
  const snap = await fetchSnapshot(Number(arg('--limit', 120)) || 120);
  const outIdx = process.argv.indexOf('--out');
  if (outIdx > -1) {
    fs.writeFileSync(process.argv[outIdx + 1], JSON.stringify(snap, null, 2));
    console.log(`snapshot written to ${process.argv[outIdx + 1]} (${snap.usable_count}/${snap.raw_count} usable)`);
  } else {
    console.log(JSON.stringify(snap, null, 2));
  }
}
