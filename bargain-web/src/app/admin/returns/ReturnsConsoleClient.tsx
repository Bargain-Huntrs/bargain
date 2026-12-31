"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import { authService } from "@/lib/authService";
import { getReturnsQueue, resolveReturn, type AdminReturn } from "@/lib/api";

/* the human review queue the returns policy promises buyers — "a human reviews
 * disputes" is a contractual commitment (terms §16), this is where the human
 * sits. evidence chain front and center: reason code, buyer photos, order
 * context. refunds execute real money — every destructive action confirms. */
export default function ReturnsConsoleClient() {
  const [token, setToken] = useState<string | null>(null);
  const [queue, setQueue] = useState<AdminReturn[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [shipping, setShipping] = useState<Record<string, string>>({});

  const load = useCallback((t: string) => {
    getReturnsQueue(t).then(setQueue).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) { window.location.href = "/login?next=/admin/returns"; return; }
    setToken(t);
    load(t);
  }, [load]);

  async function act(ret: AdminReturn, action: "refund_returnless" | "approve_physical" | "mark_received" | "deny") {
    if (!token) return;
    if ((action === "refund_returnless" || action === "deny") &&
        !window.confirm(action === "refund_returnless"
          ? `Refund $${(ret.refundAmount || ret.totalPrice || 0).toFixed(2)} to ${ret.buyerEmail}? Stripe executes immediately.`
          : "Deny this return? The buyer reads your note.")) return;
    if (action === "deny" && !note.trim()) { setError("denial needs the note — the buyer reads it"); return; }
    setBusy(ret.id); setError(null);
    try {
      await resolveReturn(token, ret.id, {
        action,
        note: note.trim() || undefined,
        shipping_paid_by: (shipping[ret.id] as "buyer" | "seller" | "platform") || undefined,
      });
      const messages: Record<string, string> = { refund_returnless: "refunded — buyer emailed.", approve_physical: "approved — buyer has instructions.",
        mark_received: "received + refunded — item restocked.", deny: "denied — buyer told why." };
      setNotice(messages[action] || "done.");
      setOpen(null); setNote("");
      load(token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "resolution failed");
    } finally { setBusy(null); }
  }

  const waiting = (queue || []).filter((r) => r.status === "requested");
  const inFlight = (queue || []).filter((r) => r.status !== "requested");

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">returns review</h1>
          <div className="flex gap-3 text-xs">
            <Link href="/admin/sellers" className="text-emerald-400 hover:underline">sellers</Link>
            <Link href="/admin/warehouse" className="text-emerald-400 hover:underline">warehouse</Link>
            <Link href="/admin/crm" className="text-emerald-400 hover:underline">crm</Link>
          </div>
        </div>
        {notice && <p className="text-sm text-emerald-400 mb-4">{notice}</p>}
        {error && <p className="text-sm text-red-400 mb-4">{error}</p>}
        {!queue && !error && <div className="h-24 rounded-2xl bg-[#141414] animate-pulse" />}

        <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">waiting on you ({waiting.length})</h2>
        <div className="space-y-3 mb-10">
          {queue && waiting.length === 0 && <p className="text-sm text-[#666]">queue empty — every buyer answered.</p>}
          {waiting.map((r) => (
            <div key={r.id} className="rounded-2xl border border-amber-900/40 bg-[#111] p-4">
              <div className="flex items-start gap-3 flex-wrap">
                {r.itemPhotos[0] && <img src={r.itemPhotos[0]} alt="" className="h-14 w-14 rounded-xl object-cover shrink-0" />}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold truncate">{r.itemTitle}</p>
                  <p className="text-xs text-[#777]">
                    {r.buyerEmail} · ${(r.totalPrice || 0).toFixed(2)} · {r.reasonCode?.replace(/_/g, " ") || "no reason"}
                    {" · "}{r.requestedAt ? new Date(r.requestedAt).toLocaleDateString() : ""}
                  </p>
                  {r.reason && <p className="text-xs text-[#999] mt-1 italic">&ldquo;{r.reason}&rdquo;</p>}
                </div>
                <button onClick={() => { setOpen(open === r.id ? null : r.id); setNote(""); }}
                  className="rounded-lg bg-emerald-500 px-4 py-1.5 text-xs font-bold text-black hover:bg-emerald-400 shrink-0">
                  {open === r.id ? "close" : "review"}
                </button>
              </div>

              {open === r.id && (
                <div className="mt-3 border-t border-[#222] pt-3 space-y-3">
                  {(r.photoUrls || []).length > 0 && (
                    <div>
                      <p className="text-[11px] text-[#888] mb-1.5">buyer evidence — the item as it is now:</p>
                      <div className="flex gap-2 flex-wrap">
                        {r.photoUrls.map((p, i) => (
                          <a key={i} href={p.url} target="_blank" rel="noreferrer">
                            <img src={p.url} alt="" className="h-20 w-20 rounded-lg object-cover border border-[#2c2c2c] hover:border-emerald-500" />
                          </a>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-[#888]">return shipping paid by:</span>
                    {["seller", "buyer", "platform"].map((who) => (
                      <button key={who}
                        onClick={() => setShipping((s) => ({ ...s, [r.id]: who }))}
                        className={`rounded-lg border px-2.5 py-1 ${(shipping[r.id] || (r.shippingPaidBy ?? "buyer")) === who ? "border-emerald-500 text-emerald-300" : "border-[#2c2c2c] text-[#777]"}`}>
                        {who}
                      </button>
                    ))}
                    {r.shippingPaidBy === "seller" && <span className="text-[10px] text-emerald-400/80">auto: seller-fault code</span>}
                  </div>
                  <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2}
                    placeholder="note — required for denial, optional otherwise (buyer reads it)"
                    className="w-full rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm focus:outline-none focus:border-emerald-500" />
                  <div className="flex gap-2 flex-wrap">
                    <button onClick={() => act(r, "refund_returnless")} disabled={busy === r.id}
                      className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
                      refund now — keep the item
                    </button>
                    <button onClick={() => act(r, "approve_physical")} disabled={busy === r.id}
                      className="rounded-lg border border-[#333] px-4 py-2 text-xs hover:border-emerald-500 disabled:opacity-40">
                      approve — ship it back
                    </button>
                    <button onClick={() => act(r, "deny")} disabled={busy === r.id}
                      className="rounded-lg border border-red-900 px-4 py-2 text-xs text-red-300 hover:bg-red-950/40 disabled:opacity-40">
                      deny
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>

        {inFlight.length > 0 && (
          <>
            <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">in flight — waiting for the item ({inFlight.length})</h2>
            <div className="space-y-2">
              {inFlight.map((r) => (
                <div key={r.id} className="rounded-2xl border border-[#232323] bg-[#111] p-4 flex items-center justify-between flex-wrap gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold truncate">{r.itemTitle}</p>
                    <p className="text-xs text-[#777]">{r.buyerEmail} · {r.status}</p>
                  </div>
                  <button onClick={() => act(r, "mark_received")} disabled={busy === r.id}
                    className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40 shrink-0">
                    item arrived — refund
                  </button>
                </div>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}
