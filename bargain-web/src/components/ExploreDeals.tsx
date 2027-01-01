"use client";

/* Explore-format deal discovery — owner directive 2027-01-01: every deals
 * dropdown link leads back to the feed grammar, modeled on tiktok.com/explore:
 * horizontal category pills on top, masonry media grid below, no corporate
 * list pages. One component, many lenses — each route pre-scopes the sort/
 * filter and keeps its own server-rendered h1/intro for search indexing. */

import { useEffect, useMemo, useRef, useState, useCallback } from "react";
import Link from "next/link";
import {
  getPublicDeals, batchFeedLikes, type ArbitrageDeal,
} from "@/lib/api";

export type ExploreMode = "best" | "trending" | "today" | "clearance" | "retailer" | "over50" | "under10" | "drops";

/* retailer feeds hand us breadcrumb paths — leaf is the category, path is
 * noise, nav artifacts are never the category. same normalization as the feed
 * so pills and chips can never disagree. */
function cleanCategory(raw: string): string {
  const segs = (raw || "").split(/[>/|]/).map((s) => s.trim().toLowerCase()).filter(Boolean)
    .filter((s) => !/^shop\s+(by|all|for)\b/.test(s) && s !== "all");
  if (!segs.length) return "";
  return segs[segs.length - 1].replace(/^all\s+/, "");
}

function discountPercent(deal: ArbitrageDeal): number {
  if (!deal.historical_avg || deal.historical_avg <= deal.buy_price) return 0;
  return Math.round(((deal.historical_avg - deal.buy_price) / deal.historical_avg) * 100);
}

function dollarSavings(deal: ArbitrageDeal): number {
  if (deal.historical_avg && deal.historical_avg > deal.buy_price) {
    return deal.historical_avg - deal.buy_price;
  }
  return 0;
}

function bigImageUrl(url: string): string {
  return url.replace(/\._AC_[A-Z0-9,]+_\./, "._AC_SL1500_.");
}

function retailerName(retailer?: string): string {
  if (!retailer) return "";
  const map: Record<string, string> = {
    amazon: "amazon", walmart: "walmart", target: "target", best_buy: "best buy",
    bestbuy: "best buy", home_depot: "home depot", homedepot: "home depot",
    lowes: "lowe's", costco: "costco", ebay: "ebay", newegg: "newegg",
    woot: "woot", bhphoto: "b&h",
  };
  return map[retailer.toLowerCase()] || retailer.replace(/_/g, " ");
}

/* deterministic aspect variance — real masonry rhythm without measuring
 * images. tall-dominant because the format is video-native even when the
 * media is product photography. */
const ASPECTS = ["aspect-[3/4]", "aspect-[3/4]", "aspect-[4/5]", "aspect-[3/4]", "aspect-square", "aspect-[4/5]"];
function aspectFor(id: string): string {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ASPECTS[h % ASPECTS.length];
}

const PAGE = 40;

export default function ExploreDeals({
  initialDeals,
  mode,
  retailer,
}: {
  initialDeals: ArbitrageDeal[];
  mode: ExploreMode;
  retailer?: string;
}) {
  const [deals, setDeals] = useState<ArbitrageDeal[]>(initialDeals);
  const [activePill, setActivePill] = useState("all");
  const [likes, setLikes] = useState<Record<string, { total: number; recent: number }>>({});
  const [loadingMore, setLoadingMore] = useState(false);
  const [exhausted, setExhausted] = useState(false);
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  const offsetRef = useRef(initialDeals.length);

  /* like state — social proof overlay + the trending sort key */
  useEffect(() => {
    const ids = deals.map((d) => d.id).filter((id) => !(id in likes));
    if (!ids.length) return;
    batchFeedLikes("deal", ids).then((counts) => {
      setLikes((prev) => ({ ...prev, ...counts }));
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [deals]);

  const scoped = useMemo(() => {
    let rows = deals.filter((d) => !!d.image_url);
    if (mode === "today") {
      const cutoff = Date.now() - 48 * 3600 * 1000;
      const fresh = rows.filter((d) => d.detected_at && new Date(d.detected_at).getTime() >= cutoff);
      if (fresh.length >= 8) rows = fresh;
      rows = rows.slice().sort((a, b) =>
        (new Date(b.detected_at || 0).getTime()) - (new Date(a.detected_at || 0).getTime()));
    } else if (mode === "best") {
      rows = rows.slice().sort((a, b) => dollarSavings(b) - dollarSavings(a) || discountPercent(b) - discountPercent(a));
    } else if (mode === "clearance") {
      rows = rows.filter((d) => discountPercent(d) >= 40)
        .sort((a, b) => discountPercent(b) - discountPercent(a));
    } else if (mode === "over50") {
      rows = rows.filter((d) => discountPercent(d) >= 50)
        .sort((a, b) => discountPercent(b) - discountPercent(a));
    } else if (mode === "under10") {
      rows = rows.filter((d) => d.buy_price > 0 && d.buy_price < 10)
        .sort((a, b) => discountPercent(b) - discountPercent(a));
    } else if (mode === "drops") {
      rows = rows.slice().sort((a, b) => discountPercent(b) - discountPercent(a) || dollarSavings(b) - dollarSavings(a));
    } else if (mode === "trending") {
      rows = rows.slice().sort((a, b) =>
        (likes[b.id]?.recent || 0) - (likes[a.id]?.recent || 0) ||
        (likes[b.id]?.total || 0) - (likes[a.id]?.total || 0) ||
        discountPercent(b) - discountPercent(a));
    } else {
      rows = rows.slice().sort((a, b) => discountPercent(b) - discountPercent(a));
    }
    return rows;
  }, [deals, mode, likes]);

  const pills = useMemo(() => {
    const counts = new Map<string, number>();
    for (const d of scoped) {
      const c = cleanCategory(d.category || d.niche || "");
      if (c) counts.set(c, (counts.get(c) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 18).map(([c]) => c);
  }, [scoped]);

  const visible = useMemo(() => {
    if (activePill === "all") return scoped;
    return scoped.filter((d) => cleanCategory(d.category || d.niche || "") === activePill);
  }, [scoped, activePill]);

  const loadMore = useCallback(async () => {
    if (loadingMore || exhausted) return;
    setLoadingMore(true);
    try {
      const more = await getPublicDeals(PAGE, offsetRef.current, undefined, retailer);
      if (!more.length) { setExhausted(true); return; }
      offsetRef.current += more.length;
      setDeals((prev) => {
        const seen = new Set(prev.map((d) => d.id));
        return [...prev, ...more.filter((d) => !seen.has(d.id))];
      });
      if (more.length < PAGE) setExhausted(true);
    } catch { /* next scroll retries */ } finally {
      setLoadingMore(false);
    }
  }, [loadingMore, exhausted, retailer]);

  useEffect(() => {
    const el = sentinelRef.current;
    if (!el) return;
    const obs = new IntersectionObserver((entries) => {
      if (entries[0]?.isIntersecting) loadMore();
    }, { rootMargin: "900px" });
    obs.observe(el);
    return () => obs.disconnect();
  }, [loadMore]);

  return (
    <div>
      {/* category pill bar — horizontally scrollable, thumb-friendly */}
      <div className="sticky top-0 z-20 -mx-4 px-4 py-3 bg-zinc-950/90 backdrop-blur-md">
        <div className="flex gap-2 overflow-x-auto no-scrollbar" style={{ scrollbarWidth: "none" }}>
          {["all", ...pills].map((pill) => (
            <button
              key={pill}
              onClick={() => setActivePill(pill)}
              className={`shrink-0 rounded-full px-4 py-1.5 text-[13px] font-medium transition-colors ${
                activePill === pill
                  ? "bg-white text-zinc-950"
                  : "bg-zinc-800/80 text-zinc-300 hover:bg-zinc-700"
              }`}
            >
              {pill}
            </button>
          ))}
        </div>
      </div>

      {/* masonry grid — css columns, break-inside-avoid per tile */}
      <div className="columns-2 sm:columns-3 lg:columns-4 xl:columns-5 gap-2 pt-2 [&>*]:mb-2">
        {visible.map((deal) => {
          const pct = discountPercent(deal);
          const likeCount = likes[deal.id]?.total || 0;
          return (
            <Link
              key={deal.id}
              href={`/deals/${deal.id}`}
              className="block break-inside-avoid group"
            >
              <div className={`relative w-full ${aspectFor(deal.id)} overflow-hidden rounded-lg bg-zinc-900`}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={bigImageUrl(deal.image_url || "")}
                  alt={deal.title}
                  loading="lazy"
                  referrerPolicy="no-referrer"
                  className="absolute inset-0 h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/10 to-black/30" />
                {pct > 0 && (
                  <div className="absolute left-2 top-2 rounded-md bg-red-600 px-1.5 py-0.5 text-[11px] font-bold text-white shadow-lg">
                    -{pct}%
                  </div>
                )}
                <div className="absolute inset-x-0 bottom-0 p-2.5">
                  <div className="flex items-baseline gap-1.5">
                    <span className="text-[15px] font-bold text-white">${deal.buy_price.toFixed(2)}</span>
                    {deal.historical_avg && deal.historical_avg > deal.buy_price && (
                      <span className="text-[11px] text-zinc-400 line-through">${deal.historical_avg.toFixed(2)}</span>
                    )}
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-zinc-300">
                    <span className="flex items-center gap-1">
                      <svg width="11" height="11" viewBox="0 0 24 24" fill={likeCount > 0 ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" className={likeCount > 0 ? "text-red-500" : "text-zinc-400"}>
                        <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z" />
                      </svg>
                      {likeCount > 0 ? likeCount : ""}
                    </span>
                    {retailerName(deal.retailer) && (
                      <span className="text-zinc-500">{retailerName(deal.retailer)}</span>
                    )}
                  </div>
                </div>
              </div>
              <p className="mt-1.5 line-clamp-2 px-0.5 text-[12px] leading-snug text-zinc-300">
                {deal.title}
              </p>
            </Link>
          );
        })}
      </div>

      {!visible.length && (
        <p className="py-20 text-center text-sm text-zinc-500">nothing in this category yet — check back in a bit</p>
      )}

      <div ref={sentinelRef} className="h-px" />
      {loadingMore && (
        <p className="py-6 text-center text-xs uppercase tracking-widest text-zinc-600">loading more finds…</p>
      )}
      {exhausted && visible.length > 20 && (
        <p className="py-8 text-center text-[11px] uppercase tracking-widest text-zinc-700">
          the end of the feed is never the end — new finds daily
        </p>
      )}
    </div>
  );
}
