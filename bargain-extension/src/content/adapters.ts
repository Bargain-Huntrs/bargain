/**
 * Retailer PDP adapters — defensive extraction only.
 *
 * Rules (spec): read only data already present in the user-rendered page
 * (DOM, JSON-LD, meta tags, page state objects). Never scrape additional
 * pages, never issue requests to retailer domains, never crash the host
 * page — every adapter body is wrapped by the caller in try/catch, and
 * every helper here fails soft to undefined.
 */
import type { ExtractedProduct, Retailer } from "../shared/types";

export const EXTRACTOR_VERSION = "0.1.0";

function text(el: Element | null | undefined): string | undefined {
  const t = el?.textContent?.trim();
  return t || undefined;
}

function meta(selector: string): string | undefined {
  const el = document.querySelector<HTMLMetaElement>(selector);
  return el?.content?.trim() || undefined;
}

function parsePrice(raw: string | undefined | null): number | undefined {
  if (!raw) return undefined;
  const m = raw.replace(/,/g, "").match(/\$?\s*(\d+(?:\.\d{1,2})?)/);
  if (!m) return undefined;
  const n = parseFloat(m[1]);
  return Number.isFinite(n) && n >= 0 ? n : undefined;
}

interface JsonLdNode {
  "@type"?: string | string[];
  name?: string;
  sku?: string;
  mpn?: string;
  gtin?: string;
  gtin12?: string;
  gtin13?: string;
  gtin14?: string;
  upc?: string;
  model?: string;
  brand?: string | { name?: string };
  image?: string | string[] | { url?: string }[];
  offers?: unknown;
  [k: string]: unknown;
}

function jsonLdProducts(): JsonLdNode[] {
  const out: JsonLdNode[] = [];
  for (const el of Array.from(document.querySelectorAll('script[type="application/ld+json"]'))) {
    try {
      const data = JSON.parse(el.textContent || "");
      const nodes = Array.isArray(data) ? data : [data];
      for (const node of nodes) {
        if (!node || typeof node !== "object") continue;
        // handle @graph wrappers
        const candidates = node["@graph"] && Array.isArray(node["@graph"]) ? node["@graph"] : [node];
        for (const c of candidates) {
          const t = c?.["@type"];
          const types = Array.isArray(t) ? t : [t];
          if (types.includes("Product")) out.push(c as JsonLdNode);
        }
      }
    } catch {
      // malformed JSON-LD is common — never fatal
    }
  }
  return out;
}

function ldBrand(brand: JsonLdNode["brand"]): string | undefined {
  if (!brand) return undefined;
  if (typeof brand === "string") return brand;
  return brand.name || undefined;
}

function ldImage(image: JsonLdNode["image"]): string | undefined {
  if (!image) return undefined;
  if (typeof image === "string") return image;
  if (Array.isArray(image)) {
    const first = image[0];
    if (typeof first === "string") return first;
    return first?.url;
  }
  return undefined;
}

interface OfferLike {
  price?: number | string;
  priceCurrency?: string;
  availability?: string;
}

function ldOffer(offers: unknown): OfferLike | undefined {
  if (!offers) return undefined;
  const o = Array.isArray(offers) ? offers[0] : offers;
  if (!o || typeof o !== "object") return undefined;
  const offer = o as OfferLike & { priceSpecification?: { price?: number | string } };
  if (offer.price == null && offer.priceSpecification?.price != null) {
    return { ...offer, price: offer.priceSpecification.price };
  }
  return offer;
}

function deepFindKeys(obj: unknown, keys: string[], depth = 0, found: Record<string, unknown> = {}): Record<string, unknown> {
  if (depth > 6 || obj == null || typeof obj !== "object") return found;
  if (Array.isArray(obj)) {
    for (const v of obj.slice(0, 20)) deepFindKeys(v, keys, depth + 1, found);
    return found;
  }
  for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
    if (keys.includes(k) && found[k] === undefined && v != null && (typeof v === "string" || typeof v === "number")) {
      found[k] = v;
    }
    if (typeof v === "object" && v !== null && Object.keys(found).length < keys.length) {
      deepFindKeys(v, keys, depth + 1, found);
    }
  }
  return found;
}

function pageState(): unknown {
  // Retailers embed initial state in script tags; try the common ones.
  for (const id of ["__NEXT_DATA__", "__PRELOADED_STATE__", "__INITIAL_STATE__"]) {
    const el = document.getElementById(id);
    if (el?.textContent) {
      try {
        return JSON.parse(el.textContent);
      } catch {
        /* not json */
      }
    }
  }
  return undefined;
}


const NON_NEW_CONDITION_RE = /(geek squad certified refurbished|certified refurbished|factory refurbished|manufacturer refurbished|refurbished|open[-\s]?box|restored|renewed|pre[-\s]?owned|\bused\b)/i;

function normalizeRetailCondition(raw: string | undefined): string | undefined {
  if (!raw) return undefined;
  const t = raw.toLowerCase();
  if (/open[-\s]?box/.test(t)) return "open_box";
  if (/refurbished|renewed|restored/.test(t)) return "refurbished";
  if (/pre[-\s]?owned|\bused\b/.test(t)) return "used";
  if (/\bnew\b/.test(t)) return "new";
  return undefined;
}

/** Condition is part of product identity for comps. Retail PDPs generally omit
 * "new" because it is the default, so after checking explicit non-new signals
 * we use the retailer default rather than silently mixing comp conditions. */
function inferRetailCondition(title: string, extraText?: string): string {
  const hay = `${title}\n${extraText || ""}`.slice(0, 1500);
  const m = hay.match(NON_NEW_CONDITION_RE);
  if (m) return normalizeRetailCondition(m[1]) || "unknown";
  if (/\bbrand new\b|\bnew\b/i.test(title)) return "new";
  return "new"; // retail-default baseline; explicit marketplace exceptions above win
}

const ERROR_TITLE = /couldn.?t find|page not found|\b404\b|error occurred|access denied|robot|unusual activity|are you a human|something went wrong/i;
function isErrorTitle(t: string): boolean {
  return ERROR_TITLE.test(t);
}

function canonical(): string {
  const link = document.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href;
  return (link || location.href).split("#")[0];
}

function baseProduct(retailer: Retailer): ExtractedProduct {
  return {
    retailer,
    canonicalUrl: canonical(),
    title: "",
    currency: "USD",
    categoryHints: [],
    extractionConfidence: 0,
    extractorVersion: EXTRACTOR_VERSION,
  };
}

// ── Walmart ────────────────────────────────────────────────
// PDP: walmart.com/ip/<slug>/<id> or /ip/<id>
function walmart(): ExtractedProduct | null {
  const m = location.pathname.match(/^\/ip\/(?:[^/]+\/)?(\d+)/);
  if (!m) return null;
  const p = baseProduct("walmart");
  p.retailerItemId = m[1];

  const ld = jsonLdProducts()[0];
  if (ld) {
    p.title = ld.name || "";
    p.brand = ldBrand(ld.brand);
    p.mpn = ld.mpn;
    p.upc = ld.upc || ld.gtin12 || ld.gtin13 || ld.gtin14 || ld.gtin;
    p.gtin = ld.gtin || ld.gtin13 || ld.gtin14;
    p.imageUrl = ldImage(ld.image);
    const offer = ldOffer(ld.offers);
    if (offer?.price != null) p.price = parsePrice(String(offer.price));
  }

  const state = pageState();
  if (state) {
    const found = deepFindKeys(state, ["upc", "gtin", "model", "mpn", "brand", "manufacturerProductId", "condition", "offerCondition"]);
    if (!p.upc && typeof found.upc === "string") p.upc = found.upc;
    if (!p.gtin && typeof found.gtin === "string") p.gtin = found.gtin;
    if (!p.model && typeof found.model === "string") p.model = found.model;
    if (!p.brand && typeof found.brand === "string") p.brand = found.brand;
    if (!p.mpn && typeof found.mpn === "string") p.mpn = found.mpn;
    if (!p.mpn && typeof found.manufacturerProductId === "string") p.mpn = found.manufacturerProductId;
    const cond = normalizeRetailCondition(String(found.condition || found.offerCondition || ""));
    if (cond) p.condition = cond;
    // walmart price lives deep in state; try common shape
    try {
      const priceInfo = deepFindKeys(state, ["currentPrice", "priceString"]);
      if (p.price == null && priceInfo.currentPrice != null) p.price = parsePrice(String(priceInfo.currentPrice));
    } catch {
      /* soft */
    }
  }

  if (!p.title) p.title = text(document.querySelector('h1[itemprop="name"]')) || text(document.querySelector("h1")) || "";
  if (p.price == null) {
    p.price = parsePrice(text(document.querySelector('[itemprop="price"]')))
      ?? parsePrice(text(document.querySelector('[data-testid="price-wrap"] [aria-hidden="true"]')))
      ?? parsePrice(meta('meta[itemprop="price"]'));
  }
  // list/was price
  p.listPrice = parsePrice(text(document.querySelector('[data-testid="price-wrap"] del, [data-testid="price-wrap"] [data-automation-id="strike-price"]')))
    ?? parsePrice(text(document.querySelector("del, .strike")));
  if (!p.condition) {
    const condElText = text(document.querySelector('[data-testid*="condition" i], [class*="condition" i]'));
    // Only small badge/label-like nodes are condition evidence; a huge container
    // can accidentally import marketplace recommendations from lower on the page.
    const safeCondEl = condElText && condElText.length <= 180 ? condElText : undefined;
    const conditionText = [safeCondEl, meta('meta[property="og:title"]'), document.title].filter(Boolean).join("\n");
    p.condition = inferRetailCondition(p.title, conditionText);
  }

  if (!p.title) return null;
  if (isErrorTitle(p.title)) return null;
  // fail closed: with no price we need structured evidence this is a real
  // product (JSON-LD product node or an identifier) — otherwise walmart
  // soft-404s and interstitials would fire garbage queries.
  if (p.price == null && !ld && !p.upc && !p.gtin && !p.mpn && !p.model) return null;
  if (p.price == null) return finish(p, 0.5);
  return finish(p, 0.9);
}

// ── Target ─────────────────────────────────────────────────
// PDP: target.com/p/<slug>/-/A-<tcin>
function target(): ExtractedProduct | null {
  const m = location.pathname.match(/\/p\/[^/]+\/-\/A-(\d+)/) || location.pathname.match(/\/p\/(?:[^/]+\/)?A-(\d+)/);
  const tcinMatch = m || location.search.match(/tcin=(\d+)/) || location.hash.match(/A-(\d+)/);
  if (!tcinMatch) {
    // some target PDPs render /p/<slug> with state-only identity — require at least /p/
    if (!location.pathname.startsWith("/p/")) return null;
  }
  const p = baseProduct("target");
  if (tcinMatch) p.retailerItemId = tcinMatch[1];

  const ld = jsonLdProducts()[0];
  if (ld) {
    p.title = ld.name || "";
    p.brand = ldBrand(ld.brand);
    p.mpn = ld.mpn;
    p.upc = ld.upc || ld.gtin12 || ld.gtin13 || ld.gtin;
    p.gtin = ld.gtin || ld.gtin13;
    p.imageUrl = ldImage(ld.image);
    const offer = ldOffer(ld.offers);
    if (offer?.price != null) p.price = parsePrice(String(offer.price));
    if (!p.retailerItemId && ld.sku) p.retailerItemId = ld.sku;
  }

  const state = pageState();
  if (state) {
    const found = deepFindKeys(state, ["tcin", "upc", "gtin", "brand", "mpn", "model"]);
    if (!p.retailerItemId && found.tcin != null) p.retailerItemId = String(found.tcin);
    if (!p.upc && typeof found.upc === "string") p.upc = found.upc;
    if (!p.gtin && typeof found.gtin === "string") p.gtin = found.gtin;
    if (!p.brand && typeof found.brand === "string") p.brand = found.brand;
  }

  if (!p.title) p.title = text(document.querySelector('h1[data-test="product-title"]')) || text(document.querySelector("h1")) || "";
  if (p.price == null) {
    p.price = parsePrice(text(document.querySelector('[data-test="product-price"]')))
      ?? parsePrice(meta('meta[property="product:price:amount"]'));
  }
  p.listPrice = parsePrice(text(document.querySelector('[data-test="product-price"] del, [data-test="product-comparison-price"]')));

  if (!p.title) return null;
  if (isErrorTitle(p.title)) return null;
  if (p.price == null && !ld && !p.upc && !p.gtin && !p.mpn) return null;
  return finish(p, p.price != null ? 0.85 : 0.55);
}

// ── Best Buy ───────────────────────────────────────────────
// PDP: bestbuy.com/site/<slug>/<skuId>.p
function bestBuy(): ExtractedProduct | null {
  // legacy: /site/<slug>/<skuId>.p — current: /product/<slug>/<itemId>
  const legacy = location.pathname.match(/\/site\/[^/]+\/(\d+)\.p/) || location.search.match(/skuId=(\d+)/);
  // New-style IDs are either the opaque product token directly after the slug
  // or a numeric/alphanumeric /sku/<id> variant. Never capture the literal
  // "sku" path segment as the item id.
  const skuVariant = location.pathname.match(/\/product\/[^/]+\/sku\/([A-Z0-9]+)/i);
  const current = skuVariant || location.pathname.match(/\/product\/[^/]+\/([A-Z0-9]{6,})/i);
  const m = legacy || current;
  if (!m) return null;
  const p = baseProduct("best_buy");
  p.retailerItemId = m[1];

  const ld = jsonLdProducts()[0];
  if (ld) {
    p.title = ld.name || "";
    p.brand = ldBrand(ld.brand);
    p.mpn = ld.mpn || ld.model;
    p.model = ld.model;
    p.upc = ld.upc || ld.gtin12 || ld.gtin13 || ld.gtin;
    p.gtin = ld.gtin || ld.gtin13;
    p.imageUrl = ldImage(ld.image);
    const offer = ldOffer(ld.offers);
    if (offer?.price != null) p.price = parsePrice(String(offer.price));
  }

  const state = pageState();
  if (state) {
    const found = deepFindKeys(state, ["upc", "gtin", "modelNumber", "model", "brand", "mpn", "condition", "productCondition"]);
    if (!p.upc && typeof found.upc === "string") p.upc = found.upc;
    if (!p.model && typeof found.modelNumber === "string") p.model = found.modelNumber;
    if (!p.model && typeof found.model === "string") p.model = found.model;
    if (!p.brand && typeof found.brand === "string") p.brand = found.brand;
    const cond = normalizeRetailCondition(String(found.condition || found.productCondition || ""));
    if (cond) p.condition = cond;
  }

  if (!p.title) p.title = text(document.querySelector(".sku-title h1, h1.heading-5, h1")) || "";
  if (p.price == null) {
    p.price = parsePrice(text(document.querySelector('[data-testid="customer-price"] span, .priceView-customer-price span')))
      ?? parsePrice(text(document.querySelector(".priceView-hero-price span")))
      ?? parsePrice(meta('meta[property="product:price:amount"]'));
  }
  p.listPrice = parsePrice(text(document.querySelector(".priceView-price-strike, del")));
  if (!p.condition) {
    const condElText = text(document.querySelector('[class*="condition" i], [data-testid*="condition" i], .open-box-condition, .open-box-label'));
    const safeCondEl = condElText && condElText.length <= 180 ? condElText : undefined;
    const conditionText = [
      safeCondEl,
      meta('meta[property="og:title"]'),
      document.title,
    ].filter(Boolean).join("\n");
    p.condition = inferRetailCondition(p.title, conditionText);
  }

  if (!p.title) return null;
  if (isErrorTitle(p.title)) return null;
  if (p.price == null && !ld && !p.upc && !p.gtin && !p.mpn && !p.model) return null;
  return finish(p, p.price != null ? 0.85 : 0.55);
}

function finish(p: ExtractedProduct, confidence: number): ExtractedProduct {
  p.title = p.title.replace(/\s+/g, " ").trim().slice(0, 500);
  p.extractionConfidence = confidence;
  // strip user-specific params; keep path
  try {
    const u = new URL(p.canonicalUrl);
    p.canonicalUrl = u.origin + u.pathname;
  } catch {
    /* keep as-is */
  }
  return p;
}

const ADAPTERS: Record<Retailer, () => ExtractedProduct | null> = {
  walmart,
  target,
  best_buy: bestBuy,
};

export function retailerForHost(host: string): Retailer | null {
  if (host.includes("walmart.com")) return "walmart";
  if (host.includes("target.com")) return "target";
  if (host.includes("bestbuy.com")) return "best_buy";
  return null;
}

// error pages / bot walls / interstitials — analyzing these is worse than
// analyzing nothing (verified: walmart 404s and press-and-hold walls both
// carry an <h1> that naive extraction would treat as a product title).
const HOSTILE_TITLE_RE = /robot or human|quick verification|press\s*&\s*hold|are you a robot|captcha|access denied|couldn'?t find|page not found|something went wrong|service unavailable|pardon the interruption|verify your identity/i;

function pageLooksHostile(): boolean {
  try {
    const h1 = document.querySelector("h1")?.textContent || "";
    const title = document.title || "";
    return HOSTILE_TITLE_RE.test(h1) || HOSTILE_TITLE_RE.test(title);
  } catch {
    return false;
  }
}

/** Extract from the current page. Never throws — returns null when the page
 * is not a supported PDP or too little data is present (fail closed). */
export function extractProduct(): ExtractedProduct | null {
  try {
    const retailer = retailerForHost(location.host);
    if (!retailer) return null;
    if (pageLooksHostile()) return null;
    const product = ADAPTERS[retailer]();
    if (!product) return null;
    if (!product.title || product.title.length < 4) return null;
    if (HOSTILE_TITLE_RE.test(product.title)) return null;
    // minimum product signal: without a price OR a strong identifier OR a
    // brand, there is nothing honest to analyze — fail closed rather than
    // shipping junk queries upstream.
    const hasIdentity = !!(product.upc || product.gtin || product.mpn || product.model || product.brand);
    if (product.price == null && !hasIdentity) return null;
    return product;
  } catch {
    return null;
  }
}
