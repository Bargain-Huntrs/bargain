/**
 * Lens content script — intentionally dumb (spec): detect PDP, extract,
 * render panel, relay messages. No tokens, no direct API calls, no retailer
 * network traffic.
 */
import { extractProduct } from "./adapters";
import { LensPanel } from "./panel";
import type { AnalysisResult, AnalyzePreferences, ExtractedProduct, Msg } from "../shared/types";

function send<T = unknown>(msg: Msg): Promise<T> {
  return new Promise((resolve, reject) => {
    try {
      chrome.runtime.sendMessage(msg, (resp) => {
        if (chrome.runtime.lastError) {
          reject(new Error(chrome.runtime.lastError.message));
          return;
        }
        resolve(resp as T);
      });
    } catch (e) {
      reject(e as Error);
    }
  });
}

interface AnalyzeResponse {
  ok: boolean;
  result?: AnalysisResult;
  error?: string;
  quota?: { tier: string; limit: number; reset_at: string };
}

let panel: LensPanel | null = null;
let currentProduct: ExtractedProduct | null = null;
let currentResult: AnalysisResult | null = null;
let lastAnalyzedKey: string | null = null;
let analyzing = false;

function productKey(p: ExtractedProduct): string {
  return `${p.retailer}:${p.retailerItemId || p.upc || p.canonicalUrl}`;
}

// Per-product user corrections live in localStorage keyed by retailer+item.
// They are intentionally local-first: instant on repeat visits even when the
// account is offline, and never sent anywhere except as the comp query itself.
function correctionStorageKey(p: ExtractedProduct): string {
  return `lens-query-correction:${productKey(p)}`;
}

function savedCorrection(p: ExtractedProduct): string | null {
  try {
    const q = localStorage.getItem(correctionStorageKey(p));
    return q && q.trim().length >= 3 ? q.trim() : null;
  } catch {
    return null;
  }
}

function rememberCorrection(p: ExtractedProduct, q: string | null) {
  try {
    if (q && q.trim().length >= 3) localStorage.setItem(correctionStorageKey(p), q.trim());
    else localStorage.removeItem(correctionStorageKey(p));
  } catch {
    /* storage can be unavailable in hardened browsing modes — non-fatal */
  }
}

const FORCE_REFRESH_COOLDOWN_MS = 15 * 60_000; // matches the server-side minimum re-fetch interval
function forceRefreshStorageKey(p: ExtractedProduct): string {
  return `lens-force-refresh-at:${productKey(p)}`;
}
function forceRefreshCooldownMs(p: ExtractedProduct | null): number {
  if (!p) return 0;
  try {
    const last = Number(localStorage.getItem(forceRefreshStorageKey(p)) || 0);
    return Math.max(0, FORCE_REFRESH_COOLDOWN_MS - (Date.now() - last));
  } catch {
    return 0;
  }
}
function markForceRefresh(p: ExtractedProduct) {
  try { localStorage.setItem(forceRefreshStorageKey(p), String(Date.now())); } catch { /* soft */ }
}

async function ensurePanel(): Promise<LensPanel> {
  if (panel) return panel;
  panel = new LensPanel({
    onConnect: startConnect,
    onCorrectQuery: (q) => void correctQuery(q),
    onSave: () => void saveAnalysis(),
    onRequestProduct: () => void requestProduct(),
    onBolo: () => void addBolo(),
    onBought: () => void addHaul(),
    onCopyTitle: () => void copyTitle(),
    onOpenFull: () => void openFull(),
    onRecompute: (buy, sell, ship, tax) => void reanalyze({ buy_price: buy, sell_price: sell, shipping_out: ship, tax_rate: tax }),
    onForceRefresh: () => void forceRefresh(),
    onResetQuery: () => void resetQueryCorrection(),
    forceRefreshCooldownSeconds: () => Math.ceil(forceRefreshCooldownMs(currentProduct) / 1000),
  });
  panel.mount();
  return panel;
}

async function startConnect() {
  // 128-bit random pairing token — the web connect page registers its hash;
  // this script never sees the resulting credentials.
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  const token = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  await send({ type: "start-pairing", pairingToken: token, deviceLabel: "Browser extension" });
  const p = await ensurePanel();
  p.renderError("Connect page opened in a new tab — sign in there and this panel will activate automatically.", false);
  // watch for auth completion, then analyze
  const timer = setInterval(async () => {
    const resp = await send<{ ok: boolean; auth?: { authed: boolean } }>({ type: "get-auth" });
    if (resp?.auth?.authed) {
      clearInterval(timer);
      lastAnalyzedKey = null;
      void analyzeAndRender();
    }
  }, 2500);
  setTimeout(() => clearInterval(timer), 6 * 60 * 1000);
}

async function analyzeAndRender(prefs: Partial<AnalyzePreferences> = {}) {
  const product = currentProduct;
  if (!product || analyzing) return;
  analyzing = true;
  const p = await ensurePanel();
  try {
    const authResp = await send<{ ok: boolean; auth?: { authed: boolean } }>({ type: "get-auth" });
    if (!authResp?.auth?.authed) {
      p.renderSignedOut();
      return;
    }
    const corrected = savedCorrection(product);
    const effectivePrefs = { ...prefs };
    if (corrected && effectivePrefs.custom_query == null) effectivePrefs.custom_query = corrected;
    p.renderLoading(product, !!effectivePrefs.force_refresh);
    const resp = await send<AnalyzeResponse>({ type: "analyze", product, preferences: effectivePrefs });
    if (!resp?.ok) {
      if (resp?.error === "signed_out") {
        p.renderSignedOut();
      } else if (resp?.error === "quota_exhausted" && resp.quota) {
        p.renderQuotaExhausted(resp.quota);
      } else if (resp?.error === "provider_outage") {
        p.renderError("Sold-comp provider is unavailable right now — try again shortly.", true, () => void analyzeAndRender());
      } else {
        p.renderError("Analysis failed — try again in a moment.", true, () => void analyzeAndRender());
      }
      return;
    }
    if (resp.result) {
      currentResult = resp.result;
      lastAnalyzedKey = productKey(product);
      p.render(resp.result, product);
    }
  } catch {
    p.renderError("Extension error — try reloading the page.", true, () => void analyzeAndRender());
  } finally {
    analyzing = false;
  }
}

async function reanalyze(prefs: Partial<AnalyzePreferences>) {
  lastAnalyzedKey = null; // force a fresh pass
  await analyzeAndRender(prefs);
}

async function correctQuery(query: string) {
  if (!currentResult) return;
  const p = await ensurePanel();
  p.renderLoading(currentProduct!);
  const resp = await send<AnalyzeResponse>({ type: "correct-query", analysisId: currentResult.analysis_id, query });
  if (resp?.ok && resp.result && currentProduct) {
    rememberCorrection(currentProduct, query);
    currentResult = resp.result;
    p.render(resp.result, currentProduct);
    p.notify("Correction saved for this product on this browser.");
  } else {
    p.renderError("Correction failed — try again.", true);
    if (currentResult && currentProduct) p.render(currentResult, currentProduct);
  }
}

async function forceRefresh() {
  const product = currentProduct;
  if (!product) return;
  const remaining = forceRefreshCooldownMs(product);
  const p = await ensurePanel();
  if (remaining > 0) {
    if (currentResult) p.render(currentResult, product);
    const secs = Math.ceil(remaining / 1000);
    p.notify(`Fresh comps were just pulled for this product — force refresh unlocks in ${secs > 90 ? `~${Math.ceil(secs / 60)}m` : `${secs}s`}.`);
    return;
  }
  markForceRefresh(product);
  await reanalyze({ force_refresh: true });
}

async function resetQueryCorrection() {
  if (!currentProduct) return;
  rememberCorrection(currentProduct, null);
  await reanalyze({ force_refresh: false });
}

function toast(p: LensPanel, msg: string) {
  if (p) p.notify(msg);
  console.debug("[lens]", msg);
}

async function saveAnalysis() {
  if (!currentResult) return;
  await send({ type: "save-analysis", analysisId: currentResult.analysis_id });
  currentResult.saved = true;
  if (currentProduct && panel) panel.render(currentResult, currentProduct);
}

async function requestProduct(quantity: number = 1) {
  if (!currentProduct) return;
  const resp = await send<{ ok: boolean; data?: { duplicate?: boolean; demand_count?: number } }>({
    type: "product-request",
    product: currentProduct,
    quantity,
  });
  if (resp?.ok && resp.data?.duplicate) {
    toast(panel!, "Already requested — demand vote counted");
  } else if (resp?.ok) {
    const n = resp.data?.demand_count;
    toast(panel!, n && n > 1 ? `Requested — ${n} shoppers want this` : "Requested — added to the sourcing queue");
  } else {
    toast(panel!, "Request failed");
  }
}

async function addBolo() {
  if (!currentProduct) return;
  const resp = await send<{ ok: boolean }>({
    type: "bolo-create",
    payload: {
      list_type: "bolo",
      title: currentProduct.title.slice(0, 500),
      url: currentProduct.canonicalUrl,
      target_price: currentResult?.comps?.median ?? undefined,
      notes: currentResult ? `Lens analysis ${currentResult.analysis_id} — est. profit ${currentResult.profit?.net_profit ?? "?"}` : "via Lens",
    },
  });
  toast(panel!, resp?.ok ? "Added to BOLO" : "BOLO failed");
  if (currentResult && currentProduct && panel) panel.render(currentResult, currentProduct);
}

async function addHaul() {
  if (!currentProduct) return;
  const resp = await send<{ ok: boolean }>({
    type: "haul-create",
    payload: {
      title: currentProduct.title.slice(0, 500),
      buy_price: currentResult?.profit?.buy_price ?? currentProduct.price,
      quantity: 1,
      notes: `via Lens — ${currentProduct.canonicalUrl} — est. sell ${currentResult?.profit?.sell_price ?? "?"} / est. profit ${currentResult?.profit?.net_profit ?? "?"}`,
    },
  });
  toast(panel!, resp?.ok ? "Haul entry created" : "Haul failed");
  if (currentResult && currentProduct && panel) panel.render(currentResult, currentProduct);
}

function ebayTitle(product: ExtractedProduct, result: AnalysisResult | null): string {
  // keyword-front-loaded, ~80 chars: brand + model + core title tokens
  const parts: string[] = [];
  if (product.brand) parts.push(product.brand);
  if (product.mpn || product.model) parts.push((product.mpn || product.model)!);
  const titleCore = product.title
    .replace(new RegExp(product.brand || "^$", "i"), "")
    .replace(/[^\w\s\-/]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  parts.push(titleCore);
  let out = parts.join(" ").replace(/\s+/g, " ").trim();
  if (out.length > 80) out = out.slice(0, 80).replace(/\s\S*$/, "");
  void result;
  return out;
}

async function copyTitle() {
  if (!currentProduct) return;
  const t = ebayTitle(currentProduct, currentResult);
  try {
    await navigator.clipboard.writeText(t);
  } catch {
    // clipboard can fail without focus — fall back to a selection copy
    const ta = document.createElement("textarea");
    ta.value = t;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
  }
  toast(panel!, "Title copied");
}

function openFull() {
  const url = currentResult
    ? `https://bargainhuntrs.com/extension/analysis/${currentResult.analysis_id}`
    : "https://bargainhuntrs.com/dashboard";
  window.open(url, "_blank", "noopener");
}

// ── PDP detection + SPA navigation handling ──
async function checkPage() {
  const product = extractProduct();
  if (!product) {
    // not a supported PDP — fail closed, remove any stale panel
    if (panel && !currentProduct) {
      panel.destroy();
      panel = null;
    }
    currentProduct = null;
    return;
  }
  const key = productKey(product);
  const isNewProduct = key !== lastAnalyzedKey || !currentProduct || product.canonicalUrl !== currentProduct.canonicalUrl;
  currentProduct = product;
  if (!isNewProduct) return;
  // debounce extraction — SPA pages settle asynchronously
  setTimeout(() => void analyzeAndRender(), 350);
}

// history hook for SPA navigations
(function hookHistory() {
  const fire = () => {
    lastAnalyzedKey = null;
    setTimeout(() => void checkPage(), 250);
  };
  const origPush = history.pushState;
  history.pushState = function (...args) {
    const r = origPush.apply(this, args);
    fire();
    return r;
  };
  const origReplace = history.replaceState;
  history.replaceState = function (...args) {
    const r = origReplace.apply(this, args);
    fire();
    return r;
  };
  window.addEventListener("popstate", fire);
})();

// lazy extraction retry — retailers hydrate prices/JSON-LD after first paint
let retries = 0;
const bootTimer = setInterval(() => {
  retries += 1;
  if (retries > 6) {
    clearInterval(bootTimer);
    return;
  }
  if (!currentProduct || currentProduct.price == null) {
    lastAnalyzedKey = null;
    void checkPage();
  } else {
    clearInterval(bootTimer);
  }
}, 1200);

void checkPage();
