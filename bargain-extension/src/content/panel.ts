/**
 * Lens overlay panel — Shadow DOM, dark brand design.
 *
 * Security rules (spec): every extracted/API string is rendered via
 * textContent — never innerHTML. The page is hostile input.
 */
import type { AnalysisResult, ExtractedProduct } from "../shared/types";
import { epnRoverUrl } from "../shared/epn";

const HOST_ID = "bargain-lens-host";

const CSS = `
  :host {
    all: initial;
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  .lens-root {
    position: fixed;
    top: 96px;
    right: 16px;
    width: 340px;
    max-height: calc(100vh - 128px);
    z-index: 2147483646;
    display: flex;
    flex-direction: column;
    background: linear-gradient(160deg, #0d1220 0%, #101828 100%);
    border: 1px solid #1f2a44;
    border-radius: 14px;
    box-shadow: 0 12px 40px rgba(0,0,0,0.55), 0 0 0 1px rgba(245,176,65,0.06);
    color: #e6ebf5;
    overflow: hidden;
    transition: transform .25s ease, opacity .25s ease;
  }
  .lens-root.collapsed { transform: translateX(calc(100% - 44px)); }
  .lens-root.collapsed .lens-body, .lens-root.collapsed .lens-actions { display: none; }

  .lens-header {
    display: flex; align-items: center; gap: 8px;
    padding: 10px 12px;
    background: rgba(245,176,65,0.07);
    border-bottom: 1px solid #1f2a44;
    cursor: default;
    user-select: none;
  }
  .lens-dot {
    width: 22px; height: 22px; border-radius: 6px; flex: none;
    background: radial-gradient(circle at 35% 35%, #f5b041, #b97a12);
    display: flex; align-items: center; justify-content: center;
    font-size: 13px; font-weight: 800; color: #101828;
  }
  .lens-title { font-size: 13px; font-weight: 700; letter-spacing: .02em; color: #f5b041; }
  .lens-sub { font-size: 10px; color: #8b97b1; margin-top: 1px; }
  .lens-header-btns { margin-left: auto; display: flex; gap: 4px; }
  .icon-btn {
    width: 24px; height: 24px; border-radius: 6px; border: none; cursor: pointer;
    background: transparent; color: #8b97b1; font-size: 14px; line-height: 1;
    display: flex; align-items: center; justify-content: center;
  }
  .icon-btn:hover { background: #1c2740; color: #e6ebf5; }

  .lens-collapse-tab {
    position: absolute; left: 0; top: 40%;
    width: 44px; height: 100%;
    display: none;
  }
  .lens-root.collapsed .lens-collapse-tab {
    display: flex; align-items: center; justify-content: center;
    cursor: pointer;
  }
  .lens-root.collapsed .lens-header { border-bottom: none; }

  .lens-body {
    overflow-y: auto;
    padding: 12px;
    display: flex; flex-direction: column; gap: 12px;
    scrollbar-width: thin;
    scrollbar-color: #2a3a5f transparent;
  }
  .lens-body::-webkit-scrollbar { width: 6px; }
  .lens-body::-webkit-scrollbar-thumb { background: #2a3a5f; border-radius: 3px; }

  .prod-title {
    font-size: 12px; color: #aebad4; line-height: 1.35;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  }

  .score-row { display: flex; align-items: center; gap: 10px; }
  .score-ring {
    width: 58px; height: 58px; border-radius: 50%; flex: none;
    display: flex; align-items: center; justify-content: center;
    font-size: 19px; font-weight: 800;
    position: relative;
  }
  .score-verdict { font-size: 12px; font-weight: 700; letter-spacing: .03em; text-transform: uppercase; }
  .score-cap { font-size: 10px; color: #8b97b1; margin-top: 3px; line-height: 1.3; }

  .money-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .money-cell {
    background: #131c31; border: 1px solid #1f2a44; border-radius: 8px; padding: 7px 9px;
  }
  .money-cell .lbl { font-size: 9px; text-transform: uppercase; letter-spacing: .06em; color: #71809d; }
  .money-cell .val { font-size: 15px; font-weight: 700; margin-top: 2px; }
  .profit-pos { color: #2ecc71; }
  .profit-neg { color: #e74c3c; }
  .profit-zero { color: #95a5c6; }

  .section {
    background: #131c31; border: 1px solid #1f2a44; border-radius: 10px; padding: 9px 10px;
  }
  .section-h {
    font-size: 10px; text-transform: uppercase; letter-spacing: .07em; color: #71809d;
    margin-bottom: 7px; display: flex; align-items: center; gap: 6px;
  }
  .section-h .freshness { margin-left: auto; font-size: 9px; color: #5b6a88; text-transform: none; letter-spacing: 0; }

  .stat-line { display: flex; justify-content: space-between; font-size: 12px; padding: 2.5px 0; color: #c5cfe4; }
  .stat-line .k { color: #8b97b1; }
  .stat-line .v { font-weight: 600; }

  .factor { margin-bottom: 6px; }
  .factor:last-child { margin-bottom: 0; }
  .factor-lbl { display: flex; justify-content: space-between; font-size: 10px; color: #8b97b1; margin-bottom: 3px; }
  .factor-bar { height: 5px; border-radius: 3px; background: #1c2740; overflow: hidden; }
  .factor-fill { height: 100%; border-radius: 3px; background: linear-gradient(90deg, #b97a12, #f5b041); transition: width .4s ease; }

  .conf-pill {
    display: inline-flex; align-items: center; gap: 5px;
    font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 20px;
    text-transform: uppercase; letter-spacing: .05em;
  }
  .conf-high { background: rgba(46,204,113,.15); color: #2ecc71; border: 1px solid rgba(46,204,113,.35); }
  .conf-med { background: rgba(245,176,65,.13); color: #f5b041; border: 1px solid rgba(245,176,65,.35); }
  .conf-low { background: rgba(231,76,60,.13); color: #e74c3c; border: 1px solid rgba(231,76,60,.4); }
  .conf-note { font-size: 10px; color: #8b97b1; margin-top: 5px; line-height: 1.4; }

  .sample {
    display: flex; justify-content: space-between; align-items: baseline; gap: 8px;
    font-size: 11px; padding: 4px 0; border-top: 1px solid #1a2440;
  }
  .sample:first-of-type { border-top: none; }
  .sample a { color: #aebad4; text-decoration: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
  .sample a:hover { color: #f5b041; text-decoration: underline; }
  .sample .sp { font-weight: 700; color: #e6ebf5; flex: none; }
  .sample .sd { color: #5b6a88; font-size: 9px; flex: none; }

  .warn-strip {
    border: 1px solid rgba(231,76,60,.4); background: rgba(231,76,60,.1);
    border-radius: 8px; padding: 7px 9px; font-size: 11px; color: #f0a99f; line-height: 1.4;
  }
  .info-strip {
    border: 1px solid rgba(245,176,65,.35); background: rgba(245,176,65,.08);
    border-radius: 8px; padding: 7px 9px; font-size: 11px; color: #f5cf8e; line-height: 1.4;
  }

  .lens-actions {
    border-top: 1px solid #1f2a44; padding: 9px 10px;
    display: grid; grid-template-columns: 1fr 1fr; gap: 6px;
    background: #0e1524;
  }
  .act-btn {
    border: 1px solid #2a3a5f; background: #16203a; color: #c5cfe4;
    font-size: 11px; font-weight: 600; padding: 7px 6px; border-radius: 8px;
    cursor: pointer; text-align: center; transition: background .15s, border-color .15s;
  }
  .act-btn:hover { background: #1c2a4a; border-color: #3a4f7f; color: #fff; }
  .act-btn.primary {
    background: linear-gradient(135deg, #b97a12, #f5b041);
    border-color: transparent; color: #101828; font-weight: 700;
  }
  .act-btn.primary:hover { filter: brightness(1.1); }
  .act-btn.done { border-color: rgba(46,204,113,.5); color: #2ecc71; }
  .act-btn:disabled { opacity: .45; cursor: default; }
  .act-btn.wide { grid-column: 1 / -1; }

  .edit-row { display: flex; gap: 5px; margin-top: 7px; }
  .edit-input {
    flex: 1; background: #0e1524; border: 1px solid #2a3a5f; border-radius: 7px;
    color: #e6ebf5; font-size: 11px; padding: 6px 8px; outline: none; min-width: 0;
  }
  .edit-input:focus { border-color: #f5b041; }
  .edit-go {
    background: #16203a; border: 1px solid #2a3a5f; color: #f5b041;
    font-size: 11px; font-weight: 700; border-radius: 7px; padding: 6px 10px; cursor: pointer; flex: none;
  }
  .edit-go:hover { background: #1c2a4a; }

  .num-inputs { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-top: 7px; }
  .num-field { display: flex; flex-direction: column; gap: 2px; }
  .num-field label { font-size: 9px; color: #71809d; text-transform: uppercase; letter-spacing: .05em; }
  .num-field input {
    background: #0e1524; border: 1px solid #2a3a5f; border-radius: 6px;
    color: #e6ebf5; font-size: 12px; padding: 5px 7px; outline: none; width: 100%;
  }
  .num-field input:focus { border-color: #f5b041; }

  .loading-box { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 26px 10px; }
  .spinner {
    width: 26px; height: 26px; border-radius: 50%;
    border: 3px solid #1f2a44; border-top-color: #f5b041;
    animation: lens-spin 0.9s linear infinite;
  }
  @keyframes lens-spin { to { transform: rotate(360deg); } }
  .loading-txt { font-size: 11px; color: #8b97b1; }

  .fee-line { display: flex; justify-content: space-between; font-size: 10.5px; color: #8b97b1; padding: 1.5px 0; }
  .fee-line .fv { color: #c5cfe4; }

  .signin-box { padding: 20px 14px; text-align: center; }
  .signin-box p { font-size: 12px; color: #aebad4; line-height: 1.5; margin-bottom: 12px; }
  .signin-btn {
    display: inline-block; background: linear-gradient(135deg, #b97a12, #f5b041);
    color: #101828; font-size: 12px; font-weight: 700; border: none;
    padding: 9px 18px; border-radius: 8px; cursor: pointer;
  }
  .quota-meter { margin-top: 8px; }
  .quota-lbl { font-size: 9px; color: #71809d; display: flex; justify-content: space-between; margin-bottom: 3px; }
  .disclaimer { font-size: 9px; color: #5b6a88; line-height: 1.4; text-align: center; padding: 0 4px; }
  details.score-how { font-size: 10px; color: #8b97b1; }
  details.score-how summary { cursor: pointer; color: #aebad4; font-weight: 600; padding: 2px 0; }
  details.score-how p { line-height: 1.5; margin-top: 4px; }
`;

function el(tag: string, cls?: string, txt?: string): HTMLElement {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (txt !== undefined) e.textContent = txt;
  return e;
}

function money(n: number | null | undefined): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return "$" + n.toFixed(2);
}

function pct(n: number | null | undefined): string {
  if (n == null || !Number.isFinite(n)) return "—";
  return Math.round(n * 100) + "%";
}

function ageLabel(seconds: number | null): string {
  if (seconds == null) return "";
  if (seconds < 120) return "just now";
  if (seconds < 3600) return `updated ${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `updated ${Math.round(seconds / 3600)}h ago`;
  return `updated ${Math.round(seconds / 86400)}d ago`;
}

function dateShort(iso: string | null): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  } catch {
    return "";
  }
}

export interface PanelCallbacks {
  onCorrectQuery: (query: string) => void;
  onRequestProduct: (quantity: number) => void;
  onSave: () => void;
  onBolo: () => void;
  onBought: () => void;
  onCopyTitle: () => void;
  onOpenFull: () => void;
  onConnect: () => void;
  onRecompute: (buyPrice?: number, sellPrice?: number, shipping?: number, taxRate?: number) => void;
  onForceRefresh: () => void;
  onResetQuery: () => void;
  forceRefreshCooldownSeconds: () => number;
}

export class LensPanel {
  private host: HTMLDivElement;
  private shadow: ShadowRoot;
  private root: HTMLElement;
  private body: HTMLElement;
  private actions: HTMLElement;
  private collapsed = false;
  private cb: PanelCallbacks;

  constructor(cb: PanelCallbacks) {
    this.cb = cb;
    this.host = document.createElement("div");
    this.host.id = HOST_ID;
    this.shadow = this.host.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = CSS;
    this.shadow.appendChild(style);

    this.root = el("div", "lens-root") as HTMLElement;

    // header
    const header = el("div", "lens-header");
    const dot = el("div", "lens-dot", "◆");
    const titleWrap = el("div");
    titleWrap.appendChild(el("div", "lens-title", "BargainHuntrs Lens"));
    titleWrap.appendChild(el("div", "lens-sub", "eBay sold comps · flip check"));
    const btns = el("div", "lens-header-btns");
    const collapseBtn = document.createElement("button");
    collapseBtn.className = "icon-btn";
    collapseBtn.textContent = "◀";
    collapseBtn.title = "Collapse panel";
    collapseBtn.addEventListener("click", () => this.toggleCollapse());
    const closeBtn = document.createElement("button");
    closeBtn.className = "icon-btn";
    closeBtn.textContent = "✕";
    closeBtn.title = "Hide for this page";
    closeBtn.addEventListener("click", () => this.destroy());
    btns.appendChild(collapseBtn);
    btns.appendChild(closeBtn);
    header.appendChild(dot);
    header.appendChild(titleWrap);
    header.appendChild(btns);

    // collapse tab (visible when collapsed)
    const tab = el("div", "lens-collapse-tab");
    const tabDot = el("div", "lens-dot", "◆");
    tab.appendChild(tabDot);
    tab.addEventListener("click", () => this.toggleCollapse());

    this.body = el("div", "lens-body") as HTMLElement;
    this.actions = el("div", "lens-actions") as HTMLElement;

    this.root.appendChild(header);
    this.root.appendChild(tab);
    this.root.appendChild(this.body);
    this.root.appendChild(this.actions);
    this.shadow.appendChild(this.root);
  }

  private toggleCollapse() {
    this.collapsed = !this.collapsed;
    this.root.classList.toggle("collapsed", this.collapsed);
  }

  mount() {
    if (!document.getElementById(HOST_ID)) {
      document.documentElement.appendChild(this.host);
    }
  }

  destroy() {
    this.host.remove();
  }

  private clear() {
    this.body.textContent = "";
    this.actions.textContent = "";
  }

  renderLoading(product: ExtractedProduct, fresh = false) {
    this.clear();
    this.body.appendChild(el("div", "prod-title", product.title));
    if (fresh) this.body.appendChild(el("div", "info-strip", "Force refresh — bypassing the cached snapshot and pulling fresh sold comps. This uses one fresh-lookup credit."));
    const box = el("div", "loading-box");
    box.appendChild(el("div", "spinner"));
    box.appendChild(el("div", "loading-txt", fresh ? "Fetching fresh eBay sold comps…" : "Pulling eBay sold comps…"));
    this.body.appendChild(box);
  }

  /** Transient in-panel feedback that never uses alert()/page DOM. */
  notify(message: string) {
    const old = this.body.querySelector(".lens-notice");
    if (old) old.remove();
    const note = el("div", "info-strip lens-notice", message);
    this.body.prepend(note);
    setTimeout(() => { if (note.isConnected) note.remove(); }, 3800);
  }

  renderSignedOut() {
    this.clear();
    const box = el("div", "signin-box");
    box.appendChild(el("p", undefined, "Connect your BargainHuntrs account to see what this item actually sells for on eBay — and whether the flip clears your costs."));
    const btn = document.createElement("button");
    btn.className = "signin-btn";
    btn.textContent = "Connect account";
    btn.addEventListener("click", () => this.cb.onConnect());
    box.appendChild(btn);
    this.body.appendChild(box);
  }

  renderError(msg: string, retryable: boolean, onRetry?: () => void) {
    this.clear();
    this.body.appendChild(el("div", "warn-strip", msg));
    if (retryable && onRetry) {
      const btn = document.createElement("button");
      btn.className = "act-btn wide";
      btn.textContent = "Retry";
      btn.addEventListener("click", onRetry);
      this.actions.appendChild(btn);
    }
  }

  renderQuotaExhausted(quota: { tier: string; limit: number; reset_at: string }) {
    this.clear();
    const reset = dateShort(quota.reset_at);
    this.body.appendChild(el("div", "info-strip",
      `Monthly comp quota reached (${quota.limit} on ${quota.tier}). Cached and saved analyses stay available; fresh lookups reset ${reset || "soon"}.`));
    const btn = document.createElement("button");
    btn.className = "act-btn primary wide";
    btn.textContent = "Upgrade for more lookups";
    btn.addEventListener("click", () => this.cb.onOpenFull());
    this.actions.appendChild(btn);
  }

  render(result: AnalysisResult, product: ExtractedProduct) {
    this.clear();
    const { comps, profit, deal_score, match, cache, degraded } = result;

    this.body.appendChild(el("div", "prod-title", product.title));

    // degraded / honesty strips
    if (degraded === "provider_outage") {
      this.body.appendChild(el("div", "warn-strip", "Comp provider is having trouble — showing cached data. Try a force refresh in a few minutes."));
    } else if (degraded === "quota_exhausted") {
      this.body.appendChild(el("div", "info-strip", "Quota reached — showing your cached snapshot. Fresh lookups resume at reset."));
    }
    if (cache.force_refresh_cooled_down) {
      const mins = Math.max(1, Math.ceil((cache.retry_after_seconds || 0) / 60));
      this.body.appendChild(el("div", "info-strip",
        `These comps were freshly pulled ${ageLabel(cache.age_seconds) || "just now"} — eBay sold data doesn't move minute-to-minute, so the re-fetch was skipped and no lookup credit was used. Next fresh pull in ~${mins}m.`));
    }

    // ── score ring ──
    const scoreRow = el("div", "score-row");
    const ring = el("div", "score-ring") as HTMLElement;
    const verdict = el("div") as HTMLElement;
    if (deal_score.score != null) {
      const s = deal_score.score;
      const hue = s >= 70 ? "#2ecc71" : s >= 50 ? "#f5b041" : "#e74c3c";
      ring.style.background = `conic-gradient(${hue} ${s * 3.6}deg, #1c2740 0deg)`;
      const inner = el("div") as HTMLElement;
      inner.style.cssText = "width:46px;height:46px;border-radius:50%;background:#101828;display:flex;align-items:center;justify-content:center;";
      inner.textContent = String(s);
      ring.appendChild(inner);
      const v = s >= 70 ? "Strong flip" : s >= 50 ? "Possible flip" : "Weak / skip";
      const vEl = el("div", "score-verdict", v);
      vEl.style.color = hue;
      verdict.appendChild(vEl);
    } else {
      ring.style.background = "#1c2740";
      const inner = el("div") as HTMLElement;
      inner.style.cssText = "width:46px;height:46px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:11px;color:#8b97b1;text-align:center;";
      inner.textContent = "no data";
      ring.appendChild(inner);
      const vEl = el("div", "score-verdict", "Insufficient data");
      vEl.style.color = "#8b97b1";
      verdict.appendChild(vEl);
    }
    if (deal_score.cap_reason === "low_match_confidence") {
      verdict.appendChild(el("div", "score-cap", "Score capped — match confidence is low. Verify the comps below are the same item."));
    } else if (deal_score.cap_reason === "small_sample") {
      verdict.appendChild(el("div", "score-cap", "Score capped — very few sold comps found."));
    } else if (deal_score.score != null) {
      verdict.appendChild(el("div", "score-cap", "Estimate, not a guarantee — verify before buying."));
    }
    scoreRow.appendChild(ring);
    scoreRow.appendChild(verdict);
    this.body.appendChild(scoreRow);

    // ── profit grid ──
    if (profit) {
      const grid = el("div", "money-grid");
      const cells: Array<[string, string, string]> = [
        ["Net profit", money(profit.net_profit), profit.net_profit > 0 ? "profit-pos" : profit.net_profit < 0 ? "profit-neg" : "profit-zero"],
        ["ROI", pct(profit.roi), profit.roi > 0 ? "profit-pos" : "profit-neg"],
        ["Est. sell (median)", money(profit.sell_price), ""],
        ["Break-even", money(profit.break_even_sale_price), ""],
      ];
      for (const [lbl, val, cls] of cells) {
        const cell = el("div", "money-cell");
        cell.appendChild(el("div", "lbl", lbl));
        const v = el("div", "val", val);
        if (cls) v.classList.add(cls);
        cell.appendChild(v);
        grid.appendChild(cell);
      }
      this.body.appendChild(grid);

      // fee breakdown
      const fees = el("div", "section");
      const fh = el("div", "section-h", "Cost breakdown");
      fees.appendChild(fh);
      const lines: Array<[string, number]> = [
        ["Buy price", profit.buy_price],
        ["Sales tax (est.)", profit.tax],
        ["eBay final value fee", profit.platform_fee],
        ["Per-order fee", profit.fulfillment_fee],
        ["Shipping out (est.)", profit.shipping_out],
        ["Return risk allowance", profit.return_risk_cost],
      ];
      for (const [k, v] of lines) {
        const row = el("div", "fee-line");
        row.appendChild(el("span", undefined, k));
        row.appendChild(el("span", "fv", money(v)));
        fees.appendChild(row);
      }
      const tot = el("div", "fee-line");
      tot.style.cssText = "border-top:1px solid #1f2a44;margin-top:3px;padding-top:4px;font-weight:700;";
      tot.appendChild(el("span", undefined, "Total costs"));
      tot.appendChild(el("span", "fv", money(profit.total_costs)));
      fees.appendChild(tot);

      // editable assumptions
      const numWrap = el("div", "num-inputs");
      const mkField = (label: string, initial: number | undefined, step: string): HTMLInputElement => {
        const wrap = el("div", "num-field");
        wrap.appendChild(el("label", undefined, label));
        const input = document.createElement("input");
        input.type = "number";
        input.step = step;
        input.min = "0";
        if (initial != null) input.value = String(initial);
        wrap.appendChild(input);
        numWrap.appendChild(wrap);
        return input;
      };
      const buyIn = mkField("Buy $", profit.buy_price, "0.01");
      const sellIn = mkField("Sell $", profit.sell_price, "0.01");
      const shipIn = mkField("Ship out $", profit.shipping_out, "0.01");
      const taxIn = mkField("Tax rate", 0.08, "0.005");
      taxIn.value = String((profit.tax / (profit.buy_price || 1)) || 0.08).slice(0, 6);
      fees.appendChild(numWrap);
      const recalc = document.createElement("button");
      recalc.className = "act-btn wide";
      recalc.style.marginTop = "7px";
      recalc.textContent = "Recompute";
      recalc.addEventListener("click", () => {
        this.cb.onRecompute(
          parseFloat(buyIn.value) || undefined,
          parseFloat(sellIn.value) || undefined,
          parseFloat(shipIn.value) || undefined,
          parseFloat(taxIn.value) || undefined,
        );
      });
      fees.appendChild(recalc);
      this.body.appendChild(fees);
    } else {
      this.body.appendChild(el("div", "info-strip", "No buy price detected on the page — profit math unavailable."));
    }

    // ── comps ──
    const compSec = el("div", "section");
    const ch = el("div", "section-h");
    ch.appendChild(el("span", undefined, "eBay sold comps"));
    ch.appendChild(el("span", "freshness", ageLabel(cache.age_seconds) + (cache.state === "hit" ? " · cached" : cache.state === "stale" ? " · stale" : "")));
    compSec.appendChild(ch);

    if (comps?.comp_condition_label) {
      const condLine = el("div", "conf-note", `${comps.product_condition_label ? `Item condition: ${comps.product_condition_label} · ` : ""}${comps.comp_condition_label}`);
      condLine.style.marginBottom = "6px";
      if (comps.comp_condition_state === "mixed") condLine.style.color = "#f5cf8e";
      compSec.appendChild(condLine);
    }

    if (comps && comps.sold_count > 0) {
      const rows: Array<[string, string]> = [
        ["Median sold", money(comps.median)],
        ["Range (p25–p75)", comps.p25 != null && comps.p75 != null ? `${money(comps.p25)} – ${money(comps.p75)}` : "—"],
        ["Sold (90d)", String(comps.sold_count)],
        ["Sold (30d)", String(comps.sold_count_30d)],
        ["Velocity", `${comps.sales_per_day_30d}/day (proxy)`],
        ["Latest sale", dateShort(comps.latest_sold_at) || "—"],
      ];
      for (const [k, v] of rows) {
        const row = el("div", "stat-line");
        row.appendChild(el("span", "k", k));
        row.appendChild(el("span", "v", v));
        compSec.appendChild(row);
      }
      if (comps.samples?.length) {
        const sh = el("div", "section-h", "Recent sales");
        sh.style.marginTop = "8px";
        compSec.appendChild(sh);
        for (const s of comps.samples) {
          const row = el("div", "sample");
          const a = document.createElement("a");
          a.href = epnRoverUrl(s.url);
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          a.textContent = s.title;
          a.title = s.title;
          row.appendChild(a);
          row.appendChild(el("span", "sp", money(s.price)));
          row.appendChild(el("span", "sd", dateShort(s.sold_at)));
          compSec.appendChild(row);
        }
      }
    } else {
      compSec.appendChild(el("div", "conf-note", "No reliable sold comps found for this query. This is a statement about data, not about the deal — try editing the query below or check the item manually."));
    }
    this.body.appendChild(compSec);

    // ── match confidence ──
    const confSec = el("div", "section");
    confSec.appendChild(el("div", "section-h", "Match confidence"));
    const conf = match.confidence;
    const lvl = conf >= 0.75 ? ["conf-high", "High"] : conf >= 0.55 ? ["conf-med", "Medium"] : ["conf-low", "Low"];
    const pill = el("span", `conf-pill ${lvl[0]}`, `${lvl[1]} · ${Math.round(conf * 100)}%`);
    confSec.appendChild(pill);
    confSec.appendChild(el("div", "conf-note", match.explanation));
    const qrow = el("div", "conf-note", `Query: ${match.query_used}`);
    qrow.style.cssText = "font-style:italic;word-break:break-word;";
    confSec.appendChild(qrow);
    const editRow = el("div", "edit-row");
    const input = document.createElement("input");
    input.className = "edit-input";
    input.placeholder = "Wrong item? Fix the comp search…";
    input.value = match.query_used;
    const go = document.createElement("button");
    go.className = "edit-go";
    go.textContent = "Rerun";
    const submit = () => {
      const q = input.value.trim();
      if (q.length >= 3) this.cb.onCorrectQuery(q);
    };
    go.addEventListener("click", submit);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") submit(); });
    editRow.appendChild(input);
    editRow.appendChild(go);
    if (match.method === "user_corrected") {
      const reset = document.createElement("button");
      reset.className = "edit-go";
      reset.textContent = "Reset";
      reset.title = "Forget your correction for this product";
      reset.addEventListener("click", () => this.cb.onResetQuery());
      editRow.appendChild(reset);
    }
    confSec.appendChild(editRow);
    this.body.appendChild(confSec);

    // ── score factors ──
    if (deal_score.factors) {
      const fsec = el("div", "section");
      fsec.appendChild(el("div", "section-h", "Why this score"));
      const factors: Array<[string, number]> = [
        ["Profit / ROI", deal_score.factors.profit_roi],
        ["Demand velocity", deal_score.factors.demand_velocity],
        ["Match confidence", deal_score.factors.match_confidence],
        ["Comp sample quality", deal_score.factors.comp_sample_quality],
        ["Price stability", deal_score.factors.price_stability],
      ];
      for (const [lbl, v] of factors) {
        const f = el("div", "factor");
        const fl = el("div", "factor-lbl");
        fl.appendChild(el("span", undefined, lbl));
        fl.appendChild(el("span", undefined, Math.round(v * 100) + "%"));
        f.appendChild(fl);
        const bar = el("div", "factor-bar");
        const fill = el("div", "factor-fill") as HTMLElement;
        fill.style.width = `${Math.round(v * 100)}%`;
        bar.appendChild(fill);
        f.appendChild(bar);
        fsec.appendChild(f);
      }
      const how = document.createElement("details");
      how.className = "score-how";
      const sum = document.createElement("summary");
      sum.textContent = "How this score works";
      how.appendChild(sum);
      const p = el("p", undefined,
        "0–100 blend: 35% profit/ROI strength, 25% demand velocity, 20% match confidence, 10% comp sample size, 10% price stability. Scores cap at 49 when match confidence is low and at 59 with fewer than 3 sold comps. No comps means no score. It is decision support, not a profit guarantee.");
      how.appendChild(p);
      fsec.appendChild(how);
      this.body.appendChild(fsec);
    }

    // ── quota meter ──
    if (result.quota) {
      const q = result.quota;
      const qm = el("div", "quota-meter");
      const ql = el("div", "quota-lbl");
      ql.appendChild(el("span", undefined, `fresh lookups · ${q.tier}`));
      ql.appendChild(el("span", undefined, `${q.used}/${q.limit}`));
      qm.appendChild(ql);
      const bar = el("div", "factor-bar");
      const fill = el("div", "factor-fill") as HTMLElement;
      fill.style.width = `${Math.min(100, (q.used / Math.max(1, q.limit)) * 100)}%`;
      bar.appendChild(fill);
      qm.appendChild(bar);
      this.body.appendChild(qm);
    }

    this.body.appendChild(el("div", "disclaimer",
      "Estimates only — not affiliated with eBay, Walmart, Target, or Best Buy. Fees, shipping and demand change; verify before purchasing."));

    // ── actions ──
    const mkBtn = (label: string, cls: string, fn: () => void): HTMLButtonElement => {
      const b = document.createElement("button");
      b.className = `act-btn ${cls}`;
      b.textContent = label;
      b.addEventListener("click", fn);
      return b;
    };
    const saveBtn = mkBtn(result.saved ? "✓ Saved" : "Save", result.saved ? "done" : "", () => this.cb.onSave());
    if (result.saved) saveBtn.disabled = true;
    this.actions.appendChild(saveBtn);
    // bulk-RFQ capture — one click is quantity 1 (zero friction); the stepper
    // lets a buyer say "I want 20" — units demanded feed the sourcing pipeline
    const reqRow = el("div", "req-row");
    reqRow.style.cssText = "display:flex;align-items:center;gap:6px;width:100%";
    let qty = 1;
    const qtyLabel = el("span", undefined, "1");
    qtyLabel.style.cssText = "min-width:18px;text-align:center;font-weight:600";
    const step = (d: number) => {
      qty = Math.max(1, Math.min(9999, qty + d));
      qtyLabel.textContent = String(qty);
    };
    for (const [label, d] of [["−", -1], ["+", 1]] as const) {
      const b = el("button", "qty-step", label) as HTMLButtonElement;
      b.style.cssText = "width:26px;height:26px;border-radius:6px;border:1px solid #333;background:#1a1a1a;color:#bbb;cursor:pointer;font-size:14px;line-height:1";
      b.addEventListener("click", () => step(d as number));
      reqRow.appendChild(b);
      if (label === "−") reqRow.appendChild(qtyLabel);
    }
    const reqBtn = mkBtn("Request this product", "", () => this.cb.onRequestProduct(qty));
    reqBtn.style.flex = "1";
    reqRow.appendChild(reqBtn);
    this.actions.appendChild(reqRow);
    this.actions.appendChild(mkBtn("+ BOLO", "", () => this.cb.onBolo()));
    this.actions.appendChild(mkBtn("I bought this", "", () => this.cb.onBought()));
    this.actions.appendChild(mkBtn("Copy listing title", "", () => this.cb.onCopyTitle()));
    const cooldown = this.cb.forceRefreshCooldownSeconds();
    const cdLabel = cooldown > 90 ? `${Math.ceil(cooldown / 60)}m` : `${cooldown}s`;
    const refreshBtn = mkBtn(cooldown > 0 ? `Refresh in ${cdLabel}` : "Force refresh", "", () => this.cb.onForceRefresh());
    if (cooldown > 0) {
      refreshBtn.disabled = true;
      refreshBtn.title = "Force refresh is rate-limited per product — sold comps do not move minute-to-minute, and re-fetches consume shared quota";
    } else {
      refreshBtn.title = "Bypass cache and fetch fresh sold comps (uses one lookup credit; 15-minute per-product cooldown)";
    }
    this.actions.appendChild(refreshBtn);
    this.actions.appendChild(mkBtn("Full analysis ↗", "", () => this.cb.onOpenFull()));
  }
}
