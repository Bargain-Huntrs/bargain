"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import { authService } from "@/lib/authService";
import {
  whOpsInbound, whOpsReceive, whOpsFulfillments, whOpsAdvance,
  type OpsInbound, type OpsFulfillment,
} from "@/lib/api";

/* the ops console — the human hands inside the warehouse. receive inbound
 * (count truthfully; variance against the seller's declaration is visible,
 * never silently corrected), work the fulfillment queue pick→pack→ship.
 * advance to shipped with tracking flips the buyer's order to dispatched —
 * one truth regardless of which leg fulfills. */
export default function WarehouseOpsClient() {
  const [token, setToken] = useState<string | null>(null);
  const [inbound, setInbound] = useState<OpsInbound[]>([]);
  const [fulfillments, setFulfillments] = useState<OpsFulfillment[]>([]);
  const [receiveFor, setReceiveFor] = useState<OpsInbound | null>(null);
  const [counts, setCounts] = useState<Record<string, { qty: string; bin: string }>>({});
  const [shipForms, setShipForms] = useState<Record<string, { carrier: string; tracking: string }>>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback((t: string) => {
    whOpsInbound(t).then(setInbound).catch((e) => setError(e.message));
    whOpsFulfillments(t).then(setFulfillments).catch(() => {});
  }, []);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) { window.location.href = "/login?next=/admin/warehouse"; return; }
    setToken(t);
    load(t);
  }, [load]);

  async function receive(sh: OpsInbound) {
    if (!token) return;
    const lines = sh.expectedLines.map((l) => ({
      item_id: l.item_id,
      quantity: parseInt(counts[l.item_id]?.qty || "0") || 0,
      bin_location: counts[l.item_id]?.bin?.trim() || undefined,
    }));
    if (lines.every((l) => l.quantity === 0) && !window.confirm("All counts are zero — receive an empty shipment?")) return;
    setBusy(sh.id); setError(null);
    try {
      await whOpsReceive(token, sh.id, lines);
      setNotice("received — inventory live in bins.");
      setReceiveFor(null); setCounts({});
      load(token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "receive failed");
    } finally { setBusy(null); }
  }

  async function advance(fid: string, status: string) {
    if (!token) return;
    const form = shipForms[fid] || { carrier: "", tracking: "" };
    if (status === "shipped" && !form.tracking.trim()) { setError("shipped needs carrier + tracking — the buyer sees it"); return; }
    setBusy(fid); setError(null);
    try {
      await whOpsAdvance(token, fid, {
        status,
        carrier: form.carrier.trim() || undefined,
        tracking_number: form.tracking.trim() || undefined,
      });
      setNotice(`${status} — order updated.`);
      load(token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed");
    } finally { setBusy(null); }
  }

  const inputCls = "rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-1.5 text-sm focus:outline-none focus:border-emerald-500";

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">warehouse ops</h1>
          <Link href="/admin/crm" className="text-xs text-emerald-400 hover:underline">← crm</Link>
        </div>
        {notice && <p className="text-sm text-emerald-400 mb-4">{notice}</p>}
        {error && <p className="text-sm text-red-400 mb-4">{error}</p>}

        <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">inbound — waiting to be received ({inbound.length})</h2>
        <div className="space-y-3 mb-10">
          {inbound.length === 0 && <p className="text-sm text-[#666]">nothing inbound — the warehouse is quiet.</p>}
          {inbound.map((sh) => (
            <div key={sh.id} className="rounded-2xl border border-[#232323] bg-[#111] p-4">
              <div className="flex justify-between items-center flex-wrap gap-2">
                <div>
                  <p className="text-sm font-semibold">{sh.sellerEmail}</p>
                  <p className="text-xs text-[#777]">{sh.carrier} {sh.trackingNumber} · declared {sh.createdAt ? new Date(sh.createdAt).toLocaleDateString() : ""}</p>
                </div>
                <button onClick={() => { setReceiveFor(receiveFor?.id === sh.id ? null : sh); setCounts({}); }}
                  className="rounded-lg bg-emerald-500 px-4 py-1.5 text-xs font-bold text-black hover:bg-emerald-400">
                  {receiveFor?.id === sh.id ? "close" : "receive"}
                </button>
              </div>
              {receiveFor?.id === sh.id && (
                <div className="mt-3 border-t border-[#222] pt-3 space-y-2">
                  <p className="text-xs text-[#888]">count what actually arrived — variance shows to the seller, never silently corrected.</p>
                  {sh.expectedLines.map((l) => (
                    <div key={l.item_id} className="flex items-center gap-2">
                      <span className="text-xs flex-1 truncate">{(l.title || l.item_id).slice(0, 50)} <span className="text-[#666]">(declared {l.quantity})</span></span>
                      <input className={`${inputCls} !w-16`} placeholder="qty" inputMode="numeric"
                        value={counts[l.item_id]?.qty ?? String(l.quantity)}
                        onChange={(e) => setCounts((c) => ({ ...c, [l.item_id]: { qty: e.target.value.replace(/[^0-9]/g, ""), bin: c[l.item_id]?.bin || "" } }))} />
                      <input className={`${inputCls} !w-24`} placeholder="bin"
                        value={counts[l.item_id]?.bin || ""}
                        onChange={(e) => setCounts((c) => ({ ...c, [l.item_id]: { qty: c[l.item_id]?.qty ?? String(l.quantity), bin: e.target.value } }))} />
                    </div>
                  ))}
                  <button onClick={() => receive(sh)} disabled={busy === sh.id}
                    className="mt-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
                    {busy === sh.id ? "receiving…" : "confirm receipt"}
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">fulfillment queue ({fulfillments.length})</h2>
        <div className="space-y-3">
          {fulfillments.length === 0 && <p className="text-sm text-[#666]">nothing queued — warehoused orders land here at payment.</p>}
          {fulfillments.map((f) => (
            <div key={f.id} className="rounded-2xl border border-[#232323] bg-[#111] p-4">
              <div className="flex justify-between items-center flex-wrap gap-2">
                <div>
                  <p className="text-sm font-semibold truncate max-w-sm">{f.title}</p>
                  <p className="text-xs text-[#777]">order {f.orderId.slice(0, 8)} · {f.status}</p>
                </div>
                <div className="flex gap-1.5">
                  {f.status === "queued" && <button onClick={() => advance(f.id, "picked")} className="rounded-lg border border-[#333] px-3 py-1.5 text-xs hover:border-emerald-500">picked</button>}
                  {(f.status === "queued" || f.status === "picked") && <button onClick={() => advance(f.id, "packed")} className="rounded-lg border border-[#333] px-3 py-1.5 text-xs hover:border-emerald-500">packed</button>}
                </div>
              </div>
              <div className="mt-2 flex gap-2 items-center">
                <input className={`${inputCls} !w-28`} placeholder="carrier"
                  value={shipForms[f.id]?.carrier || ""}
                  onChange={(e) => setShipForms((sf) => ({ ...sf, [f.id]: { carrier: e.target.value, tracking: sf[f.id]?.tracking || "" } }))} />
                <input className={`${inputCls} flex-1`} placeholder="tracking number"
                  value={shipForms[f.id]?.tracking || ""}
                  onChange={(e) => setShipForms((sf) => ({ ...sf, [f.id]: { carrier: sf[f.id]?.carrier || "", tracking: e.target.value } }))} />
                <button onClick={() => advance(f.id, "shipped")} disabled={busy === f.id}
                  className="rounded-lg bg-emerald-500 px-4 py-1.5 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40 shrink-0">
                  ship it
                </button>
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
