"use client";

import { useCallback, useEffect, useState } from "react";
import {
  whCreateInbound, whListInbound, whInventory,
  type InboundShipment, type WarehouseStock, type MarketplaceItem,
} from "@/lib/api";

/* the warehouse tab — sellers declare inbound inventory for commodity items,
 * watch it get received (variance visible — what the warehouse counted vs
 * what they declared), and see live bin-level stock. nothing here costs the
 * seller anything until a physical warehouse exists; the software is ready
 * before the lease, deliberately. */
export default function WarehouseTab({ token, items }: { token: string; items: MarketplaceItem[] }) {
  const [shipments, setShipments] = useState<InboundShipment[]>([]);
  const [stock, setStock] = useState<WarehouseStock[]>([]);
  const [open, setOpen] = useState(false);
  const [lines, setLines] = useState<{ itemId: string; quantity: string }[]>([{ itemId: "", quantity: "" }]);
  const [carrier, setCarrier] = useState("");
  const [tracking, setTracking] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    whListInbound(token).then(setShipments).catch(() => {});
    whInventory(token).then(setStock).catch(() => {});
  }, [token]);
  useEffect(load, [load]);

  const commodityItems = items.filter((i) => i.inventoryType === "commodity");

  async function submit() {
    const clean = lines.filter((l) => l.itemId && parseInt(l.quantity) > 0)
      .map((l) => ({ item_id: l.itemId, quantity: parseInt(l.quantity) }));
    if (!clean.length) { setError("add at least one item with a quantity"); return; }
    setBusy(true); setError(null);
    try {
      await whCreateInbound(token, {
        lines: clean,
        carrier: carrier.trim() || undefined,
        tracking_number: tracking.trim() || undefined,
      });
      setNotice("inbound declared — when it arrives, the warehouse counts it and your stock goes live for fulfilled orders.");
      setOpen(false); setLines([{ itemId: "", quantity: "" }]); setCarrier(""); setTracking("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed");
    } finally { setBusy(false); }
  }

  const inputCls = "rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm focus:outline-none focus:border-emerald-500";

  return (
    <div className="space-y-5">
      {notice && <div className="rounded-xl border border-emerald-900/50 bg-emerald-950/30 px-4 py-3 text-sm text-emerald-300">{notice}</div>}
      {error && <div className="rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">{error}</div>}

      <div className="rounded-2xl border border-[#232323] bg-[#111] p-5">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div className="max-w-md">
            <h2 className="font-bold">send inventory to the warehouse</h2>
            <p className="text-xs text-[#888] mt-1">
              commodity items only — one-of-one finds always ship from your hands. once warehoused,
              orders fulfill centrally: you never touch a shipping label, and the ship-timer stops being your problem.
            </p>
          </div>
          <button onClick={() => setOpen((o) => !o)}
            className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-bold text-black hover:bg-emerald-400 shrink-0">
            {open ? "cancel" : "+ declare inbound"}
          </button>
        </div>

        {open && (
          <div className="mt-4 space-y-3 border-t border-[#222] pt-4">
            {commodityItems.length === 0 && (
              <p className="text-sm text-amber-400/90">no commodity listings yet — the warehouse is for multi-stock items. list one as &quot;multi-stock&quot; first.</p>
            )}
            {lines.map((l, i) => (
              <div key={i} className="flex gap-2 items-center">
                <select className={`${inputCls} flex-1`} value={l.itemId}
                  onChange={(e) => setLines((ls) => ls.map((x, xi) => xi === i ? { ...x, itemId: e.target.value } : x))}>
                  <option value="">pick a commodity item…</option>
                  {commodityItems.map((it) => <option key={it.id} value={it.id}>{it.title.slice(0, 60)}</option>)}
                </select>
                <input className={`${inputCls} !w-20`} placeholder="qty" inputMode="numeric" value={l.quantity}
                  onChange={(e) => setLines((ls) => ls.map((x, xi) => xi === i ? { ...x, quantity: e.target.value.replace(/[^0-9]/g, "") } : x))} />
                <button onClick={() => setLines((ls) => ls.filter((_, xi) => xi !== i))} className="text-[#666] hover:text-red-400 px-1">×</button>
              </div>
            ))}
            <button onClick={() => setLines((ls) => [...ls, { itemId: "", quantity: "" }])}
              className="text-xs text-emerald-400 hover:text-emerald-300">+ another line</button>
            <div className="grid grid-cols-2 gap-2">
              <input className={inputCls} placeholder="carrier (ups, fedex…)" value={carrier} onChange={(e) => setCarrier(e.target.value)} />
              <input className={inputCls} placeholder="tracking number" value={tracking} onChange={(e) => setTracking(e.target.value)} />
            </div>
            <button onClick={submit} disabled={busy}
              className="rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
              {busy ? "declaring…" : "declare shipment"}
            </button>
          </div>
        )}
      </div>

      {stock.length > 0 && (
        <div className="rounded-2xl border border-[#232323] bg-[#111] p-5">
          <h2 className="font-bold mb-3">warehoused stock</h2>
          <div className="space-y-2">
            {stock.map((s) => (
              <div key={s.id} className="flex items-center justify-between text-sm border-b border-[#1c1c1c] pb-2">
                <span className="truncate flex-1">{s.title}</span>
                <span className="text-[#888] text-xs mx-3">{s.binLocation || "unbinned"}</span>
                <span className="font-bold text-emerald-400">{s.quantity}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {shipments.length > 0 && (
        <div className="rounded-2xl border border-[#232323] bg-[#111] p-5">
          <h2 className="font-bold mb-3">inbound shipments</h2>
          <div className="space-y-3">
            {shipments.map((sh) => (
              <div key={sh.id} className="rounded-xl border border-[#1f1f1f] bg-[#0d0d0d] p-3">
                <div className="flex items-center justify-between">
                  <span className={`text-xs font-bold uppercase ${sh.status === "received" ? "text-emerald-400" : "text-amber-400"}`}>{sh.status.replace("_", " ")}</span>
                  <span className="text-xs text-[#777]">{sh.carrier} {sh.trackingNumber}</span>
                </div>
                <div className="mt-2 space-y-1">
                  {(sh.expectedLines || []).map((l, i) => {
                    const rec = (sh.receivedLines || []).find((r) => r.item_id === l.item_id);
                    const variance = rec && rec.quantity !== l.quantity;
                    return (
                      <p key={i} className="text-xs text-[#999]">
                        {(l.title || "item").slice(0, 50)} — declared {l.quantity}
                        {rec != null && (
                          <span className={variance ? "text-amber-400" : "text-emerald-400"}>
                            {" "}· counted {rec.quantity}{variance ? " ⚠ variance" : ""}{rec.bin_location ? ` · bin ${rec.bin_location}` : ""}
                          </span>
                        )}
                      </p>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
