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

async function ensurePanel(): Promise<LensPanel> {
  if (panel) return panel;
  panel = new LensPanel({
    onConnect: startConnect,
    onCorrectQuery: (q) => void correctQuery(q),
    onSave: () => void saveAnalysis(),
    onBolo: () => void addBolo(),
    onBought: () => void addHaul(),
    onCopyTitle: () => void copyTitle(),
    onOpenFull: () => void openFull(),
    onRecompute: (buy, sell, ship, tax) => void reanalyze({ buy_price: buy, sell_price: sell, shipping_out: ship, tax_rate: tax }),
    onForceRefresh: () => void reanalyze({ force_refresh: true }),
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
    p.renderLoading(product);
    const resp = await send<AnalyzeResponse>({ type: "analyze", product, preferences: prefs });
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
    currentResult = resp.result;
    p.render(resp.result, currentProduct);
  } else {
    p.renderError("Correction failed — try again.", true);
    if (currentResult && currentProduct) p.render(currentResult, currentProduct);
  }
}

function toast(p: LensPanel, msg: string) {
  // lightweight honest feedback — reuses the info strip at the top
  if (currentResult && currentProduct) {
    p.render(currentResult, currentProduct);
  }
  const note = document.createElement("div");
  note.textContent = msg;
  console.debug("[lens]", msg);
}

async function saveAnalysis() {
  if (!currentResult) return;
  await send({ type: "save-analysis", analysisId: currentResult.analysis_id });
  currentResult.saved = true;
  if (currentProduct && panel) panel.render(currentResult, currentProduct);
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
  if (!panel) {
    // debounce initial extraction — SPA pages settle asynchronously
    setTimeout(() => void analyzeAndRender(), 350);
  }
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
