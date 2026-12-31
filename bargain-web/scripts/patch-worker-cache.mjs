// Post-build patch: inject an edge-cache shim v2 into the OpenNext worker entry.
//
// v1 (2026-12-28): cache-first short-circuit before the lazy server-bundle
// import — cache hits skip loading the Next.js framework entirely (~0 CPU).
// Verified live on bargain-web: p50 CPU dropped 48ms → 12-30ms in burst hours.
//
// v3 (2026-12-31) — deploy-nonce cache keys: new deploys can never serve prior-deploy HTML
// v2 (2026-12-29) — production data showed hits alone are not enough because
// crawler traffic is long-tail unique URLs (low natural hit rate):
//   1. Junk-crawler blocklist — ahrefs/semrush/mj12/bytespider/petalbot/etc.
//      get a 403 before ANY work: zero framework boot, zero cache lookup.
//      Ports the battle-tested policy from settle-web/cache-wrapper.mjs.
//      Core search engines (Google/Bing/DDG) and AI search crawlers
//      (OAI-SearchBot, PerplexityBot) stay allowed — only scrapers/trainers
//      that never send customers are blocked.
//   2. Cache-key normalization — tracking params (utm_*, fbclid, gclid, ...)
//      make every crawler URL unique and defeat the cache; stripping them
//      collapses variants into one entry. Params sorted for stability.
//   3. cache.put failure hardened (.catch) — rejections in waitUntil can't
//      surface as invocation errors.
//
// Safety model unchanged from v1 — a response is only cached when ALL hold:
//   GET/HEAD document request, canonical host, not /api/, not /_next/,
//   no RSC/navigation indicators, no auth cookie; 200 text/html, no set-cookie.
// Pages render user-independent HTML (auth is localStorage-only — verified
// repo-wide grep), so a cached page is correct for every visitor.
// Everything fail-open: any shim error falls through to the original handler.
//
// The patcher is self-healing across versions: it strips any previously
// injected shim block (the shim is always appended at EOF after the marker
// comment) before applying the current version, so re-running after edits
// upgrades in place. Runs at the end of the cf build so every deploy keeps it.

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const workerPath = join(here, "..", ".open-next", "worker.js");

const SHIM_BEGIN = "\n// ---- edge-cache shim (scripts/patch-worker-cache.mjs) ----";
const MARKER = "__edgeCacheShimV2";

let src = readFileSync(workerPath, "utf8");

// Strip any prior shim injection (v1 or v2): the shim block is always the
// final bytes of the file, starting at the marker comment.
const shimStart = src.indexOf(SHIM_BEGIN);
if (shimStart !== -1) {
  src = src.slice(0, shimStart) + "\n";
  src = src.replace("const __origWorker = {", "export default {");
}

if (!src.includes("export default {")) {
  console.error("patch-worker-cache: `export default {` not found — entrypoint shape changed, NOT patching (deploy proceeds unshimmed)");
  process.exit(0); // fail-open: never break the deploy pipeline
}

const patched = src.replace(
  "export default {",
  "const __origWorker = {",
) + `
// ---- edge-cache shim (scripts/patch-worker-cache.mjs) ----
const ${MARKER} = true;
const __shimHosts = new Set(["bargainhuntrs.com", "www.bargainhuntrs.com"]);
const __shimAuthCookie = "bargain_auth_token";

// Junk crawlers — scrapers/trainers that never send a customer. Core search
// (googlebot/bingbot/duckduckbot) and AI search (oai-searchbot/perplexitybot)
// deliberately absent: they drive real discovery. Ported from settle-web.
const __shimBlockedUa = /(?:ahrefsbot|semrushbot|mj12bot|dotbot|dataforseobot|exabot|bytespider|petalbot|baiduspider|sogou|yandexbot|imagesiftbot|keenablebot|ai2bot|omgilibot|ccbot|gptbot|claudebot|meta-externalagent|meta-externalads|meta-webindexer|amazonbot|diffbot|youbot|cohere-ai)/i;
const __shimCoreSearchUa = /(?:googlebot|google-inspectiontool|bingbot|bingpreview|duckduckbot|duckduckgo|oai-searchbot|perplexitybot)/i;

const __shimTrackingParam = /^(utm_|fbclid|gclid|gbraid|wbraid|msclkid|mc_cid|mc_eid|igshid|ttclid|twclid|dclid|_ga|gad_source|srsltid|vero_id|wickedid|spm|mibextid|ck_subscriber_id)/i;

function __shimCacheKey(request) {
  const url = new URL(request.url);
  for (const name of [...url.searchParams.keys()]) {
    if (__shimTrackingParam.test(name)) {
      url.searchParams.delete(name);
    }
  }
  // deploy nonce: every deploy mints a fresh keyspace, so a new deploy can
  // never serve the previous deploy's HTML. orphaned entries expire naturally.
  url.searchParams.set("__dpl", "%DEPLOY_NONCE%");
  url.searchParams.sort();
  return new Request(url.toString(), { method: "GET" });
}

function __shimEligible(request) {
  if (request.method !== "GET" && request.method !== "HEAD") return false;
  const url = new URL(request.url);
  if (!__shimHosts.has(url.hostname)) return false;
  if (url.pathname.startsWith("/api/")) return false;
  if (url.pathname.startsWith("/_next/")) return false;
  if (url.searchParams.has("_rsc")) return false;
  if (request.headers.has("rsc")) return false;
  if (request.headers.has("next-router-prefetch")) return false;
  if (request.headers.has("next-router-state-tree")) return false;
  if ((request.headers.get("cookie") || "").includes(__shimAuthCookie)) return false;
  return true;
}

export default {
  async fetch(request, env, ctx) {
    try {
      // Junk crawlers: near-zero CPU rejection before any other work.
      if ((request.method === "GET" || request.method === "HEAD")) {
        const ua = request.headers.get("user-agent") || "";
        if (ua && __shimBlockedUa.test(ua) && !__shimCoreSearchUa.test(ua)) {
          return new Response("Forbidden\\n", {
            status: 403,
            headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-edge-shim": "BOT-BLOCK" },
          });
        }
      }
      if (__shimEligible(request)) {
        const cache = caches.default;
        const key = __shimCacheKey(request);
        const hit = await cache.match(key);
        if (hit) {
          const out = new Response(hit.body, hit);
          out.headers.set("x-edge-shim", "HIT");
          return out;
        }
        const resp = await __origWorker.fetch(request, env, ctx);
        try {
          const ct = resp.headers.get("content-type") || "";
          if (
            resp.status === 200 &&
            ct.includes("text/html") &&
            !resp.headers.has("set-cookie")
          ) {
            const out = new Response(resp.body, resp);
            out.headers.set("cache-control", "public, s-maxage=3600");
            out.headers.set("x-edge-shim", "MISS-STORED");
            ctx.waitUntil(cache.put(key, out.clone()).catch(() => {}));
            return out;
          }
        } catch {
          // response inspection failed — just pass through
        }
        return resp;
      }
    } catch {
      // shim failure must never break a request — fall through
    }
    return __origWorker.fetch(request, env, ctx);
  },
};
`;

const nonce = Date.now().toString(36);
writeFileSync(workerPath, patched.replaceAll("%DEPLOY_NONCE%", nonce));
console.log("patch-worker-cache: edge-cache shim v3 injected into .open-next/worker.js (deploy nonce " + nonce + ")");
