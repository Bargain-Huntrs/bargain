"use client";

/* The lens — scan anything, know its worth. The web front door onto the
 * comps oracle: same shared snapshot pool as the extension and the
 * marketplace price-check, so most queries cost zero upstream quota. */

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { lensQuery, type LensResult } from "@/lib/api";

const CONDITIONS: [string, string][] = [
  ["unknown", "any condition"],
  ["new", "new"],
  ["like_new", "like new"],
  ["good", "good"],
  ["fair", "fair"],
  ["for_parts", "for parts"],
];

const SUGGESTIONS = [
  "vitamix 5200 blender",
  "jbl bar 800 soundbar",
  "trx suspension trainer",
  "galaxy buds2 pro",
];

export default function LensClient() {
  const [token, setToken] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [condition, setCondition] = useState("unknown");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LensResult | null>(null);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    setToken(t);
    // deep-linkable: /lens?q=vitamix+5200 runs on load
    const q = new URLSearchParams(window.location.search).get("q");
    if (q) {
      setQuery(q);
      if (t) runQuery(q, "unknown", t);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function runQuery(q: string, cond: string, tok?: string | null) {
    const useToken = tok ?? token;
    if (!useToken) {
      window.location.href = "/login?next=/lens";
      return;
    }
    if (q.trim().length < 3 || busy) return;
    setBusy(true); setError(null); setResult(null);
    try {
      const res = await lensQuery(useToken, q.trim(), cond);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "the oracle is unreachable — try again shortly");
    } finally { setBusy(false); }
  }

  const stats = result?.stats;
  const inputCls = "rounded-xl bg-[#141414] border border-[#2a2a2a] px-4 py-3 text-sm focus:outline-none focus:border-emerald-500";

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed] flex flex-col">
      <Header />
      <main className="flex-1 w-full max-w-2xl mx-auto px-4 py-12">
        <div className="text-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logos/fox-head.png" alt="" className="mx-auto h-14 w-14 drop-shadow-[0_0_20px_rgba(16,185,129,0.5)]" />
          <h1 className="mt-4 text-4xl font-black tracking-tighter">
            scan anything.<br /><span className="text-emerald-400 drop-shadow-[0_0_18px_rgba(16,185,129,0.6)]">know its worth.</span>
          </h1>
          <p className="mt-3 text-sm text-[#9c9c9c] max-w-md mx-auto">
            the oracle reads real sold comps — what people actually paid, not what sellers hope to get.
            same data resellers use to buy. now it works for you.
          </p>
        </div>

        <div className="mt-8 flex flex-col sm:flex-row gap-2">
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") runQuery(query, condition); }}
            placeholder="what are you looking at? — be specific: brand, model, size"
            className={`${inputCls} flex-1 !py-4 text-base`} maxLength={300} />
          <select value={condition} onChange={(e) => setCondition(e.target.value)} className={`${inputCls} sm:w-40`}>
            {CONDITIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <button onClick={() => runQuery(query, condition)} disabled={busy || query.trim().length < 3}
            className="rounded-xl bg-emerald-500 px-6 py-4 font-bold text-black hover:bg-emerald-400 disabled:opacity-40 shadow-[0_0_24px_rgba(16,185,129,0.35)]">
            {busy ? "scanning…" : "scan it"}
          </button>
        </div>

        {!result && !busy && (
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            {SUGGESTIONS.map((s) => (
              <button key={s} onClick={() => { setQuery(s); runQuery(s, condition); }}
                className="rounded-full border border-zinc-700/60 bg-zinc-900/60 px-3.5 py-1.5 text-xs text-zinc-400 hover:border-emerald-400/50 hover:text-emerald-300 transition-colors">
                {s}
              </button>
            ))}
          </div>
        )}

        {busy && (
          <div className="mt-10 space-y-3">
            <div className="h-32 rounded-2xl bg-[#111] animate-pulse" />
            <div className="h-16 rounded-2xl bg-[#111] animate-pulse" />
          </div>
        )}

        {error && (
          <div className="mt-8 rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">{error}</div>
        )}

        {result && stats && (
          <div className="mt-10">
            {stats.median != null ? (
              <div className="rounded-2xl border border-emerald-500/25 bg-gradient-to-b from-emerald-500/10 to-transparent p-6 shadow-[0_0_40px_rgba(16,185,129,0.12)]">
                <p className="text-xs uppercase tracking-[0.25em] text-emerald-400/80">the oracle speaks — {result.query}</p>
                <div className="mt-3 flex items-end gap-4">
                  <span className="text-5xl font-black tracking-tighter text-white">${Number(stats.median).toFixed(2)}</span>
                  <span className="pb-1.5 text-sm text-[#9c9c9c]">median sold price</span>
                </div>
                {stats.p25 != null && stats.p75 != null && (
                  <p className="mt-2 text-sm text-[#9c9c9c]">
                    typical range <span className="text-white font-bold">${Number(stats.p25).toFixed(2)} – ${Number(stats.p75).toFixed(2)}</span>
                    {" "}across <span className="text-white font-bold">{stats.sold_count ?? 0}</span> real sold listings
                  </p>
                )}
                {result.cache === "hit" && (
                  <p className="mt-2 text-[11px] text-zinc-600">answered from the shared comp pool — fresh data, zero quota burned</p>
                )}
              </div>
            ) : (
              <div className="rounded-2xl border border-zinc-700/60 bg-[#111] p-6">
                <p className="text-sm text-[#9c9c9c]">
                  not enough sold data on this one — the oracle stays silent rather than guess.
                  try more specific words: brand + model + the detail that matters.
                </p>
              </div>
            )}

            {result.sampleComps.length > 0 && (
              <div className="mt-6">
                <p className="text-xs uppercase tracking-[0.25em] text-zinc-500 mb-3">recent actual sales — the receipts</p>
                <div className="space-y-2">
                  {result.sampleComps.map((c, i) => (
                    <a key={c.item_id || i} href={c.url || "#"} target="_blank" rel="noopener noreferrer"
                      className="flex items-center gap-3 rounded-xl border border-zinc-800 bg-zinc-900/50 p-3 hover:border-emerald-400/40 transition-colors">
                      {c.image && (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={c.image} alt="" className="h-12 w-12 shrink-0 rounded-lg bg-white object-contain" />
                      )}
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-zinc-200">{c.title}</p>
                        <p className="text-[11px] text-zinc-500">
                          {c.condition ? `${c.condition} · ` : ""}sold {c.sold_at ? new Date(c.sold_at).toLocaleDateString() : "recently"}
                        </p>
                      </div>
                      <span className="shrink-0 text-lg font-black text-emerald-400">${c.price.toFixed(2)}</span>
                    </a>
                  ))}
                </div>
              </div>
            )}

            <div className="mt-8 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-center">
              <p className="text-sm text-zinc-400">holding one of these?</p>
              <Link href={`/sell/new`} className="mt-1 inline-block text-sm font-bold text-emerald-400 hover:text-emerald-300">
                list it in 60 seconds — you keep 90% →
              </Link>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
