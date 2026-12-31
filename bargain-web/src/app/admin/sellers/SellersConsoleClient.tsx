"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import { authService } from "@/lib/authService";
import {
  getPartnerDirectory, approvePartner, suspendPartner, type AdminPartner,
} from "@/lib/api";

/* the vetting console — applications are a signal, approval is human
 * (vision §7). without this page the funnel literally could not complete:
 * the endpoints existed since the partner machinery shipped, but nothing
 * anywhere called them. suspend carries the fix-before-strike note —
 * the server refuses noteless suspensions on purpose. */
export default function SellersConsoleClient() {
  const [token, setToken] = useState<string | null>(null);
  const [partners, setPartners] = useState<AdminPartner[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [suspendFor, setSuspendFor] = useState<string | null>(null);
  const [note, setNote] = useState("");

  const load = useCallback((t: string) => {
    getPartnerDirectory(t).then(setPartners).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) { window.location.href = "/login?next=/admin/sellers"; return; }
    setToken(t);
    load(t);
  }, [load]);

  async function approve(p: AdminPartner) {
    if (!token) return;
    setBusy(p.userId); setError(null);
    try {
      await approvePartner(token, p.userId);
      setNotice(`${p.email} approved — welcome email already on its way.`);
      load(token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "approve failed");
    } finally { setBusy(null); }
  }

  async function suspend(p: AdminPartner) {
    if (!token) return;
    if (!note.trim()) { setError("the note is the point — what happened and what corrects it. the server refuses noteless suspensions."); return; }
    setBusy(p.userId); setError(null);
    try {
      await suspendPartner(token, p.userId, note.trim());
      setNotice(`${p.email} suspended — with the correction path in writing.`);
      setSuspendFor(null); setNote("");
      load(token);
    } catch (e) {
      setError(e instanceof Error ? e.message : "suspend failed");
    } finally { setBusy(null); }
  }

  const pending = (partners || []).filter((p) => p.status === "pending");
  const rest = (partners || []).filter((p) => p.status !== "pending");

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="flex items-center justify-between mb-6">
          <h1 className="text-2xl font-bold">sellers</h1>
          <div className="flex gap-3 text-xs">
            <Link href="/admin/crm" className="text-emerald-400 hover:underline">crm</Link>
            <Link href="/admin/warehouse" className="text-emerald-400 hover:underline">warehouse</Link>
          </div>
        </div>
        {notice && <p className="text-sm text-emerald-400 mb-4">{notice}</p>}
        {error && <p className="text-sm text-red-400 mb-4">{error}</p>}
        {!partners && !error && <div className="h-24 rounded-2xl bg-[#141414] animate-pulse" />}

        <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">
          applications waiting on you ({pending.length})
        </h2>
        <div className="space-y-3 mb-10">
          {partners && pending.length === 0 && (
            <p className="text-sm text-[#666]">queue empty — every applicant answered.</p>
          )}
          {pending.map((p) => (
            <div key={p.userId} className="rounded-2xl border border-amber-900/40 bg-[#111] p-4 flex items-center justify-between flex-wrap gap-3">
              <div>
                <p className="text-sm font-semibold">{p.email}</p>
                <p className="text-xs text-[#777]">applied {p.appliedAt ? new Date(p.appliedAt).toLocaleDateString() : "—"}</p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => approve(p)} disabled={busy === p.userId}
                  className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
                  {busy === p.userId ? "…" : "approve"}
                </button>
                <button onClick={() => { setSuspendFor(suspendFor === p.userId ? null : p.userId); setNote(""); }}
                  className="rounded-lg border border-[#333] px-4 py-2 text-xs hover:border-red-500">
                  decline
                </button>
              </div>
              {suspendFor === p.userId && (
                <div className="w-full mt-2 border-t border-[#222] pt-3">
                  <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2}
                    placeholder="why, in writing — the applicant deserves the reason"
                    className="w-full rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm focus:outline-none focus:border-emerald-500" />
                  <button onClick={() => suspend(p)} disabled={busy === p.userId}
                    className="mt-2 rounded-lg border border-red-900 px-4 py-2 text-xs text-red-300 hover:bg-red-950/40 disabled:opacity-40">
                    confirm decline
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">
          roster ({rest.length})
        </h2>
        <div className="space-y-2">
          {partners && rest.length === 0 && <p className="text-sm text-[#666]">no partners yet — the recruiting problem, not an engineering one.</p>}
          {rest.map((p) => (
            <div key={p.userId} className="rounded-2xl border border-[#232323] bg-[#111] p-4 flex items-center justify-between flex-wrap gap-3">
              <div className="min-w-0">
                <p className="text-sm font-semibold truncate">{p.email}</p>
                <p className="text-xs text-[#777]">
                  <span className={p.status === "approved" ? "text-emerald-400" : p.status === "suspended" ? "text-red-400" : ""}>{p.status}</span>
                  {" · "}{p.tier} · {p.liveListings} live · {p.provenOrders} proven · {p.disputes} disputes
                </p>
                {p.statusNote && <p className="text-[11px] text-amber-300/80 mt-1 truncate">note: {p.statusNote}</p>}
              </div>
              {p.status === "approved" && (
                <button onClick={() => { setSuspendFor(suspendFor === p.userId ? null : p.userId); setNote(""); }}
                  className="rounded-lg border border-[#333] px-3 py-1.5 text-xs hover:border-red-500 shrink-0">
                  suspend
                </button>
              )}
              {suspendFor === p.userId && p.status !== "pending" && (
                <div className="w-full mt-2 border-t border-[#222] pt-3">
                  <p className="text-[11px] text-[#888] mb-2">fix-before-strike: write what happened and what corrects it — the seller sees this note.</p>
                  <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2}
                    placeholder="what happened + what corrects it"
                    className="w-full rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm focus:outline-none focus:border-emerald-500" />
                  <button onClick={() => suspend(p)} disabled={busy === p.userId}
                    className="mt-2 rounded-lg border border-red-900 px-4 py-2 text-xs text-red-300 hover:bg-red-950/40 disabled:opacity-40">
                    confirm suspension
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
