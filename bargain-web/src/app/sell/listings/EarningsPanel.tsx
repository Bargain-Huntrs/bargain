"use client";

import { useEffect, useState } from "react";
import { getSellerEarnings, type SellerEarnings } from "@/lib/api";

function money(n: number) {
  return `$${n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
function pct(n: number | null | undefined) {
  if (n === null || n === undefined) return "—";
  return `${n > 0 ? "+" : ""}${n}%`;
}

export default function EarningsPanel({ token }: { token: string }) {
  const [data, setData] = useState<SellerEarnings | null>(null);
  const [days, setDays] = useState(30);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    getSellerEarnings(token, days).then(setData).catch((e) => setErr(e instanceof Error ? e.message : "failed"));
  }, [token, days]);

  if (err) return <p className="text-sm text-red-400 mt-6">{err}</p>;
  if (!data) return <p className="text-sm text-[#777] mt-6">loading your numbers…</p>;

  const c = data.current;
  const v: NonNullable<import("@/lib/api").SellerEarningsWindow["vsPreceding"]> = c.vsPreceding ?? { netEarningsPct: null, netSalesPct: null, grossSalesPct: null, ordersPct: null };
  const empty = c.orderCount === 0;

  return (
    <div className="mt-6">
      <div className="flex items-center gap-2 text-xs text-[#888]">
        {[7, 30, 90].map((d) => (
          <button key={d} onClick={() => { setData(null); setDays(d); }}
            className={`rounded-lg px-3 py-1.5 border ${days === d ? "border-emerald-700 bg-emerald-950/30 text-emerald-300" : "border-[#2a2a2a] bg-[#161616] text-[#999] hover:text-white"}`}>
            {d} days
          </button>
        ))}
        <span className="ml-2">vs the {days} days before</span>
      </div>

      {empty ? (
        <div className="mt-5 rounded-2xl border border-[#232323] bg-[#111] px-5 py-6">
          <p className="text-sm text-[#999]">No sales in this window yet — your first order is the hardest one. Everything after it is math.</p>
        </div>
      ) : (
        <>
          {/* the headline — net earnings, never GMV. what you actually keep. */}
          <div className="mt-5 rounded-2xl border border-emerald-900/50 bg-emerald-950/20 px-5 py-5">
            <p className="text-xs text-emerald-400/80 uppercase tracking-wide">net earnings — what you actually keep</p>
            <div className="flex items-baseline gap-3 mt-1 flex-wrap">
              <span className="text-3xl font-bold text-emerald-300">{money(c.netEarnings)}</span>
              <span className={`text-sm ${(v.netEarningsPct ?? 0) >= 0 ? "text-emerald-400" : "text-red-400"}`}>{pct(v.netEarningsPct)} vs prior</span>
            </div>
          </div>

          {/* the anatomy — where every dollar went. honest decomposition, TikTok playbook */}
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
            {([
              ["gross sales", money(c.grossSales), pct(v.grossSalesPct), `${c.orderCount} orders`],
              ["refunds", `-${money(c.refunds)}`, "", `${(c.refundRate * 100).toFixed(1)}% of orders`],
              ["net sales", money(c.netSales), pct(v.netSalesPct), ""],
              ["our commission", `-${money(c.commission)}`, "", "frozen at listing time"],
            ] as const).map(([label, val, delta, sub]) => (
              <div key={label} className="rounded-xl border border-[#232323] bg-[#111] px-4 py-3">
                <p className="text-[11px] text-[#888]">{label}</p>
                <p className="text-lg font-semibold mt-0.5">{val}</p>
                {delta && <p className="text-[11px] text-[#777]">{delta}</p>}
                {sub && <p className="text-[11px] text-[#666]">{sub}</p>}
              </div>
            ))}
          </div>

          {/* boost ROI — expense ratio per channel, never an auction */}
          <div className="mt-4 rounded-2xl border border-[#232323] bg-[#111] px-5 py-4">
            <p className="text-sm font-semibold">boost — flat fee, honest ROI</p>
            {c.boost.attributedOrders > 0 || c.boost.spend > 0 ? (
              <div className="mt-2 grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div><p className="text-[#888] text-xs">spent</p><p>{money(c.boost.spend)}</p></div>
                <div><p className="text-[#888] text-xs">boosted sales</p><p>{money(c.boost.attributedSales)} <span className="text-[#666] text-xs">({c.boost.attributedOrders} orders)</span></p></div>
                <div><p className="text-[#888] text-xs">organic sales</p><p>{money(c.boost.organicSales)}</p></div>
                <div><p className="text-[#888] text-xs">expense ratio</p><p>{c.boost.expenseRatio !== null ? `${(c.boost.expenseRatio * 100).toFixed(1)}%` : "—"}</p></div>
              </div>
            ) : (
              <p className="text-xs text-[#777] mt-1.5">No boosts in this window. Boosted items outrank everything organic in the feed — $5 flat, 72 hours, labeled Sponsored. The math either works or we say so.</p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
