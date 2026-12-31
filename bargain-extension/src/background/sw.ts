/**
 * Lens service worker — the trusted extension boundary.
 *
 * Owns tokens (content scripts never see them), performs all API calls,
 * refreshes before expiry, debounces repeat analyses, and keeps a small
 * LRU cache so repeat PDP views render instantly.
 */
import type { AnalysisResult, AnalyzePreferences, ExtractedProduct, Msg } from "../shared/types";

const API = "https://api.bargainhuntrs.com";
const WEB = "https://bargainhuntrs.com";

const DEFAULT_PREFS: AnalyzePreferences = {
  sell_platform: "ebay",
  shipping_out: 5.99,
  tax_rate: 0.08,
  force_refresh: false,
  custom_query: null,
};

interface StoredAuth {
  accessToken: string;
  refreshToken: string;
  expiresAt: number; // epoch ms
  user?: { email?: string; subscription_tier?: string; subscriptionTier?: string };
}

// ── storage helpers ──
async function loadAuth(): Promise<StoredAuth | null> {
  const { auth } = await chrome.storage.local.get("auth");
  return (auth as StoredAuth) || null;
}

async function saveAuth(auth: StoredAuth | null) {
  if (auth) await chrome.storage.local.set({ auth });
  else await chrome.storage.local.remove("auth");
}

async function loadPairing(): Promise<{ token: string; startedAt: number; deviceLabel?: string } | null> {
  const { pairing } = await chrome.storage.local.get("pairing");
  return (pairing as { token: string; startedAt: number; deviceLabel?: string }) || null;
}

async function savePairing(p: { token: string; startedAt: number; deviceLabel?: string } | null) {
  if (p) await chrome.storage.local.set({ pairing: p });
  else await chrome.storage.local.remove("pairing");
}

// ── small LRU for rendered analyses (session-scoped, minutes) ──
const LRU_MAX = 60;
const lru = new Map<string, { at: number; result: AnalysisResult }>();

function lruGet(key: string): AnalysisResult | null {
  const hit = lru.get(key);
  if (!hit) return null;
  if (Date.now() - hit.at > 30 * 60 * 1000) {
    lru.delete(key);
    return null;
  }
  lru.delete(key);
  lru.set(key, hit);
  return hit.result;
}

function lruSet(key: string, result: AnalysisResult) {
  lru.set(key, { at: Date.now(), result });
  while (lru.size > LRU_MAX) {
    const first = lru.keys().next().value;
    if (first) lru.delete(first);
  }
}

// in-flight dedupe — the same product never fans out parallel upstream lookups
const inflight = new Map<string, Promise<AnalysisResult>>();

// ── auth ──
async function refreshIfNeeded(): Promise<StoredAuth | null> {
  const auth = await loadAuth();
  if (!auth) return null;
  if (Date.now() < auth.expiresAt - 60_000) return auth;
  try {
    const resp = await fetch(`${API}/api/v1/auth/extension/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: auth.refreshToken }),
    });
    if (!resp.ok) {
      if (resp.status === 401) await saveAuth(null); // session dead — force reconnect
      return null;
    }
    const data = await resp.json();
    const next: StoredAuth = {
      accessToken: data.accessToken,
      refreshToken: data.refreshToken,
      expiresAt: Date.now() + (data.expiresIn || 3600) * 1000,
      user: auth.user,
    };
    await saveAuth(next);
    return next;
  } catch {
    return auth.expiresAt > Date.now() ? auth : null;
  }
}

async function apiFetch(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const auth = await refreshIfNeeded();
  if (!auth) throw new Error("signed_out");
  const headers = new Headers(init.headers || {});
  headers.set("Authorization", `Bearer ${auth.accessToken}`);
  if (!headers.has("Content-Type") && init.body) headers.set("Content-Type", "application/json");
  const resp = await fetch(`${API}${path}`, { ...init, headers });
  if (resp.status === 401 && retry) {
    // token may have been invalidated server-side — force one refresh cycle
    await saveAuth({ ...auth, expiresAt: 0 });
    const again = await refreshIfNeeded();
    if (!again) throw new Error("signed_out");
    headers.set("Authorization", `Bearer ${again.accessToken}`);
    return fetch(`${API}${path}`, { ...init, headers });
  }
  return resp;
}

// ── pairing ──
let pairingPollRunning = false;

async function startPairing(pairingToken: string, deviceLabel?: string) {
  await savePairing({ token: pairingToken, startedAt: Date.now(), deviceLabel });
  const url = `${WEB}/extension/connect#pt=${encodeURIComponent(pairingToken)}`;
  await chrome.tabs.create({ url });
  void pollPairing();
}

async function pollPairing() {
  if (pairingPollRunning) return;
  pairingPollRunning = true;
  // Exponential backoff: pairing typically completes in under a minute, so
  // poll fast early (responsive UX) then cheap. Fixed 2s polling burned the
  // entire hourly server rate-limit budget in the first minute of one
  // session. 2s → ×1.5 → 12s ceiling: ~30 requests over the 5-minute
  // pairing TTL instead of 150.
  const POLL_START_MS = 2000;
  const POLL_MAX_MS = 12000;
  let pollDelay = POLL_START_MS;
  try {
    for (let i = 0; i < 150; i++) {
      const pairing = await loadPairing();
      if (!pairing) return; // claimed or cancelled
      if (Date.now() - pairing.startedAt > 5 * 60 * 1000) {
        await savePairing(null);
        return;
      }
      try {
        const resp = await fetch(`${API}/api/v1/auth/extension/pair/claim`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pairing_token: pairing.token }),
        });
        if (resp.ok) {
          const data = await resp.json();
          await saveAuth({
            accessToken: data.accessToken,
            refreshToken: data.refreshToken,
            expiresAt: Date.now() + (data.expiresIn || 3600) * 1000,
            user: data.user,
          });
          await savePairing(null);
          return;
        }
        if (resp.status === 410) {
          await savePairing(null); // expired — user must restart
          return;
        }
        // 404 = not registered yet; keep polling
      } catch {
        // network flap — keep polling; the loop is bounded
      }
      await new Promise((r) => setTimeout(r, pollDelay));
      pollDelay = Math.min(pollDelay * 1.5, POLL_MAX_MS);
    }
    await savePairing(null);
  } finally {
    pairingPollRunning = false;
  }
}

// First-run onboarding — install is the one moment we may proactively open a
// first-party extension page. It explains the product and carries the same
// pairing-token JWT handoff as the popup connect flow.
chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === "install") {
    void chrome.tabs.create({ url: chrome.runtime.getURL("onboarding/onboarding.html") });
  }
});

// resume an interrupted pairing poll when the worker spins up
void (async () => {
  const pairing = await loadPairing();
  if (pairing) void pollPairing();
})();

// ── analysis ──
function cacheKey(product: ExtractedProduct): string {
  return `${product.retailer}:${product.retailerItemId || product.upc || product.canonicalUrl}`;
}

async function analyze(product: ExtractedProduct, prefs: Partial<AnalyzePreferences> = {}): Promise<AnalysisResult> {
  const key = cacheKey(product);
  const merged = { ...DEFAULT_PREFS, ...prefs };

  if (!merged.force_refresh && !merged.custom_query) {
    const hit = lruGet(key + JSON.stringify([merged.shipping_out, merged.tax_rate, merged.buy_price, merged.sell_price]));
    if (hit) return hit;
  }

  const existing = inflight.get(key);
  if (existing) return existing;

  const promise = (async () => {
    const resp = await apiFetch("/api/v1/extension/analyze", {
      method: "POST",
      body: JSON.stringify({
        product,
        preferences: merged,
        client_analysis_id: crypto.randomUUID(),
      }),
    });
    if (resp.status === 429) {
      const detail = await resp.json().catch(() => null);
      const err = new Error("quota_exhausted") as Error & { quota?: unknown };
      err.quota = detail?.detail?.quota;
      throw err;
    }
    if (resp.status === 502) {
      throw new Error("provider_outage");
    }
    if (!resp.ok) {
      throw new Error(`analyze_failed_${resp.status}`);
    }
    const result = (await resp.json()) as AnalysisResult;
    if (!merged.force_refresh && !merged.custom_query) {
      lruSet(key + JSON.stringify([merged.shipping_out, merged.tax_rate, merged.buy_price, merged.sell_price]), result);
    }
    return result;
  })();

  inflight.set(key, promise);
  try {
    return await promise;
  } finally {
    inflight.delete(key);
  }
}

// ── action helpers (existing dashboard APIs — extension tokens allowed) ──
async function postJson(path: string, payload: unknown): Promise<unknown> {
  const resp = await apiFetch(path, { method: "POST", body: JSON.stringify(payload) });
  if (!resp.ok) throw new Error(`post_failed_${resp.status}`);
  return resp.json().catch(() => ({}));
}

// ── message handling ──
chrome.runtime.onMessage.addListener((msg: Msg, _sender, sendResponse) => {
  void (async () => {
    try {
      switch (msg.type) {
        case "analyze": {
          const result = await analyze(msg.product, msg.preferences);
          sendResponse({ ok: true, result });
          break;
        }
        case "correct-query": {
          const resp = await apiFetch(`/api/v1/extension/analyze/${msg.analysisId}/correct-query`, {
            method: "POST",
            body: JSON.stringify({ query: msg.query }),
          });
          if (!resp.ok) throw new Error(`correct_failed_${resp.status}`);
          const result = (await resp.json()) as AnalysisResult;
          sendResponse({ ok: true, result });
          break;
        }
        case "save-analysis": {
          await postJson(`/api/v1/extension/analyze/${msg.analysisId}/save`, {});
          sendResponse({ ok: true });
          break;
        }
        case "haul-create": {
          const data = await postJson("/api/v1/dashboard/haul", msg.payload);
          sendResponse({ ok: true, data });
          break;
        }
        case "bolo-create": {
          const data = await postJson("/api/v1/dashboard/lists", msg.payload);
          sendResponse({ ok: true, data });
          break;
        }
        case "product-request": {
          const data = await postJson("/api/v1/extension/product-request", { product: msg.product, quantity: msg.quantity || 1 });
          sendResponse({ ok: true, data });
          break;
        }
        case "get-auth": {
          const auth = await refreshIfNeeded();
          const pairing = await loadPairing();
          sendResponse({
            ok: true,
            auth: auth
              ? { authed: true, email: auth.user?.email, tier: auth.user?.subscription_tier || auth.user?.subscriptionTier }
              : { authed: false, pairing: !!pairing },
          });
          break;
        }
        case "logout": {
          const auth = await loadAuth();
          if (auth) {
            try {
              await fetch(`${API}/api/v1/auth/extension/logout`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token: auth.refreshToken }),
              });
            } catch {
              /* best effort */
            }
          }
          await saveAuth(null);
          lru.clear();
          sendResponse({ ok: true });
          break;
        }
        case "start-pairing": {
          await startPairing(msg.pairingToken, msg.deviceLabel);
          sendResponse({ ok: true });
          break;
        }
        case "get-quota": {
          const resp = await apiFetch("/api/v1/extension/quota");
          sendResponse({ ok: resp.ok, quota: resp.ok ? await resp.json() : null });
          break;
        }
        default:
          sendResponse({ ok: false, error: "unknown_message" });
      }
    } catch (e) {
      const err = e as Error & { quota?: unknown };
      sendResponse({ ok: false, error: err.message || "unknown_error", quota: err.quota });
    }
  })();
  return true; // async response
});
