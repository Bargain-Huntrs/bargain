// Post-build patch: inject an edge-cache shim into the OpenNext worker entry.
//
// Why this exists (2026-12-28, Cloudflare CPU-limit email triage):
// bargain-web burned a median ~36ms CPU/request — over the Workers free-plan
// budget — because every HTML request booted the full Next.js server runtime,
// even for content that never changes per user. Zone-level Cache Rules would
// fix it, but the deploy token has no ruleset permissions. The worker entry
// lazy-imports the multi-MB server bundle (`await import("./server-functions/
// default/handler.mjs")`), so answering cacheable document requests BEFORE that
// point skips loading the framework entirely: near-zero CPU on cache hits.
//
// Safety model — a response is only ever cached when ALL of these hold:
//   GET/HEAD document request, canonical host, not /api/, not /_next/,
//   no RSC/navigation indicators (which negotiate different content),
//   no auth cookie present; response is 200 text/html with no set-cookie.
// Pages render user-independent HTML (auth is localStorage-only — verified
// repo-wide grep: zero server-side cookie reads), so a cached page is correct
// for every visitor. Everything fail-open: any shim error falls through to
// the original handler. Redeploying without this patch fully reverts.
//
// The patch is deterministic and idempotent: it rewrites `export default {`
// into a captured const and appends the shim wrapper. It runs at the end of
// `pnpm build:cf` (see package.json) so every future deploy keeps the shim.

import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const workerPath = join(here, "..", ".open-next", "worker.js");

const SHIM_MARKER = "__edgeCacheShim";
const src = readFileSync(workerPath, "utf8");

if (src.includes(SHIM_MARKER)) {
  console.log("patch-worker-cache: already patched, skipping");
  process.exit(0);
}

if (!src.includes("export default {")) {
  console.error("patch-worker-cache: `export default {` not found in worker.js — entrypoint shape changed, NOT patching (deploy proceeds unshimmed)");
  process.exit(0); // fail-open: never break the deploy pipeline
}

const patched = src.replace(
  "export default {",
  "const __origWorker = {",
) + `
// ---- edge-cache shim (scripts/patch-worker-cache.mjs) ----
const ${SHIM_MARKER} = true;
const __shimHosts = new Set(["bargainhuntrs.com", "www.bargainhuntrs.com"]);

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
  if ((request.headers.get("cookie") || "").includes("bargain_auth_token")) return false;
  return true;
}

export default {
  async fetch(request, env, ctx) {
    try {
      if (__shimEligible(request)) {
        const cache = caches.default;
        const hit = await cache.match(request);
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
            ctx.waitUntil(cache.put(request, out.clone()));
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

writeFileSync(workerPath, patched);
console.log("patch-worker-cache: shim injected into .open-next/worker.js");
