"use client";

import { useEffect, useState } from "react";
import { getAuction, placeBid, type AuctionState } from "@/lib/api";
import { authService } from "@/lib/authService";

/** time-boxed auction surface — the anti-TikTok format: persistent, honest,
    comp-overlay bidding. every bid shows the oracle's truth next to the number. */
export default function AuctionPanel({
  itemId,
  comps,
  compact = false,
}: {
  itemId: string;
  comps?: { median?: number | null; p25?: number | null; p75?: number | null; count?: number | null } | null;
  compact?: boolean;
}) {
  const [state, setState] = useState<AuctionState | null>(null);
  const [bidInput, setBidInput] = useState("");
  const [bidding, setBidding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [won, setWon] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());

  async function refresh() {
    try {
      const s = await getAuction(itemId);
      setState(s);
    } catch {
      /* silent — the tile still renders */
    }
  }

  useEffect(() => {
    refresh();
    const poll = setInterval(refresh, 15000);
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => { clearInterval(poll); clearInterval(tick); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [itemId]);

  if (!state || state.saleFormat !== "auction") return null;

  const endMs = state.endAt ? new Date(state.endAt).getTime() : 0;
  const remaining = endMs - now;
  const ended = state.ended || remaining <= 0;

  function fmtCountdown(ms: number): string {
    if (ms <= 0) return "ended";
    const s = Math.floor(ms / 1000);
    const d = Math.floor(s / 86400);
    const h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    if (d > 0) return `${d}d ${h}h`;
    if (h > 0) return `${h}h ${m}m`;
    return `${m}:${String(sec).padStart(2, "0")}`;
  }

  const hot = !ended && remaining < 5 * 60 * 1000;
  const current = state.currentBid ?? state.startBid ?? 0;
  const median = comps?.median ?? null;
  const underMarket = median && current ? current < median : false;

  async function place() {
    const amt = parseFloat(bidInput);
    if (!amt || amt <= 0) { setError("enter your bid"); return; }
    if (state?.minNextBid && amt < state.minNextBid) {
      setError(`minimum bid is $${state.minNextBid.toFixed(2)}`);
      return;
    }
    const token = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!token) {
      window.location.href = "/login?next=/marketplace/item/" + itemId;
      return;
    }
    setBidding(true);
    setError(null);
    try {
      const s = await placeBid(itemId, amt, token);
      setState(s);
      setWon(`bid placed — $${amt.toFixed(2)}`);
      setBidInput("");
      setTimeout(() => setWon(null), 4000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "bid failed");
    }
    setBidding(false);
  }

  return (
    <div className={`rounded-xl border ${hot ? "border-amber-500/60" : "border-[#2a2a2a]"} bg-[#111111] ${compact ? "p-3" : "p-4"}`}>
      <div className="flex items-center justify-between">
        <p className="text-[11px] uppercase tracking-wider text-[#9c9c9c] font-semibold flex items-center gap-1.5">
          <span className={`inline-block w-2 h-2 rounded-full ${ended ? "bg-[#555]" : hot ? "bg-amber-400 animate-pulse" : "bg-emerald-400 animate-pulse"}`} />
          {ended ? "auction ended" : "live auction"}
        </p>
        {!ended && (
          <span className={`text-xs font-mono font-bold tabular-nums ${hot ? "text-amber-300" : "text-[#c9c9c9]"}`}>
            {fmtCountdown(remaining)}
          </span>
        )}
      </div>

      <div className="mt-2 flex items-baseline gap-3">
        <span className={`${compact ? "text-xl" : "text-2xl"} font-bold`}>
          ${current.toFixed(2)}
        </span>
        <span className="text-xs text-[#8a8a8a]">
          {state.bidCount === 0 ? "no bids yet — starting price" : `${state.bidCount} bid${state.bidCount === 1 ? "" : "s"}`}
        </span>
      </div>

      {/* the comp overlay — the truth on screen. tiktok bids in a hype vacuum; here you bid with the oracle watching. */}
      {median != null && (
        <p className="mt-1 text-xs">
          {underMarket ? (
            <span className="text-emerald-400 font-semibold">
              {(100 - (current / median) * 100).toFixed(0)}% under market — comps median ${median.toFixed(2)}
            </span>
          ) : (
            <span className="text-[#9c9c9c]">comps median ${median.toFixed(2)} — you always know what it&apos;s worth</span>
          )}
        </p>
      )}

      {ended ? (
        <div className="mt-3 text-center">
          <p className="text-sm text-[#9c9c9c]">
            {state.bidCount > 0
              ? state.leaderIsYou
                ? "You won — check your email, your checkout link is there."
                : `Sold at auction for $${current.toFixed(2)}`
              : "ended without bids"}
          </p>
        </div>
      ) : (
        <div className="mt-3">
          {state.leaderIsYou && (
            <p className="text-xs text-emerald-400 font-semibold mb-2">you&apos;re the high bidder — don&apos;t get comfortable</p>
          )}
          <div className="flex gap-2">
            <div className="relative flex-1">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-[#777]">$</span>
              <input
                type="number"
                inputMode="decimal"
                min={state.minNextBid ?? 0}
                step="0.01"
                value={bidInput}
                onChange={(e) => setBidInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") place(); }}
                placeholder={state.minNextBid ? state.minNextBid.toFixed(2) : "your bid"}
                className="w-full rounded-lg bg-[#141414] border border-[#2a2a2a] pl-7 pr-3 py-2.5 text-sm focus:outline-none focus:border-emerald-500"
              />
            </div>
            <button
              onClick={place}
              disabled={bidding}
              className="rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-5 py-2.5 text-sm transition-colors disabled:opacity-50"
            >
              {bidding ? "…" : "Bid"}
            </button>
          </div>
          {state.minNextBid != null && state.bidCount > 0 && (
            <button
              onClick={() => setBidInput(state.minNextBid!.toFixed(2))}
              className="mt-1.5 text-[11px] text-[#8a8a8a] hover:text-emerald-300 transition-colors"
            >
              one-tap min raise: ${state.minNextBid.toFixed(2)}
            </button>
          )}
          {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
          {won && <p className="text-xs text-emerald-400 mt-2">{won}</p>}
          {state.extended && (
            <p className="text-[11px] text-amber-300/80 mt-1.5">bid in final minutes — clock extended 5 min so nobody snipes</p>
          )}
          {!compact && (
            <p className="text-[10px] text-[#666] mt-2">auctions here don&apos;t die with a stream — and sniping doesn&apos;t work: any bid in the final minutes extends the clock.</p>
          )}
        </div>
      )}
    </div>
  );
}
