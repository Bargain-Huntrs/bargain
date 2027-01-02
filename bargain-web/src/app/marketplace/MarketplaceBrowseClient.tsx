"use client";

/* Marketplace in the explore grammar — owner directive 2027-01-01: same
 * masonry media format as the deal feed (tiktok.com/explore): horizontal
 * category pills on top, masonry media grid below, price + seller overlaid
 * on the media, no corporate card grid. */

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import DropCountdown from "@/components/marketplace/DropCountdown";
import FeedChrome from "@/components/FeedChrome";
import { browseMarketplace, marketplacePhotoUrl, type MarketplaceItem } from "@/lib/api";

function scarcityLabel(item: MarketplaceItem): string | null {
  if (item.inventoryType === "one_of_one" || item.quantity === 1) return "1 available";
  if (item.quantity <= 3) return `${item.quantity} left`;
  return null;
}

/* deterministic aspect variance — same rhythm as the deal feed */
const ASPECTS = ["aspect-[3/4]", "aspect-[3/4]", "aspect-[4/5]", "aspect-[3/4]", "aspect-square", "aspect-[4/5]"];
function aspectFor(id: string): string {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ASPECTS[h % ASPECTS.length];
}

function cleanCategory(raw: string): string {
  const segs = (raw || "").split(/[>/|]/).map((s) => s.trim().toLowerCase()).filter(Boolean)
    .filter((s) => !/^shop\s+(by|all|for)\b/.test(s) && s !== "all");
  if (!segs.length) return "";
  return segs[segs.length - 1].replace(/^all\s+/, "");
}

export default function MarketplaceBrowseClient() {
  const [items, setItems] = useState<MarketplaceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activePill, setActivePill] = useState("all");

  useEffect(() => {
    browseMarketplace()
      .then(setItems)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  /* no imageless posts, ever — same doctrine as the deal feed. a tile
   * without media is a broken promise. */
  const withMedia = useMemo(() => items.filter((i) => i.photos?.length), [items]);

  const pills = useMemo(() => {
    const counts = new Map<string, number>();
    for (const i of withMedia) {
      const c = cleanCategory(i.category || "");
      if (c) counts.set(c, (counts.get(c) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 18).map(([c]) => c);
  }, [withMedia]);

  const visible = useMemo(() => {
    if (activePill === "all") return withMedia;
    return withMedia.filter((i) => cleanCategory(i.category || "") === activePill);
  }, [withMedia, activePill]);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <FeedChrome />
      <main className="mx-auto max-w-7xl px-4 pb-16">
        {loading && (
          <div className="columns-2 sm:columns-3 lg:columns-4 xl:columns-5 gap-2 pt-2 [&>*]:mb-2">
            {Array.from({ length: 10 }).map((_, i) => (
              <div key={i} className={`break-inside-avoid w-full ${ASPECTS[i % ASPECTS.length]} rounded-lg bg-zinc-900 animate-pulse`} />
            ))}
          </div>
        )}

        {error && (
          <div className="mt-6 rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">
            the feed failed to load — {error}
          </div>
        )}

        {!loading && !error && !items.length && (
          <div className="text-center py-20">
            <p className="text-lg text-zinc-400">the feed is being stocked by founding hunters right now.</p>
            <Link href="/sell" className="inline-block mt-4 text-emerald-400 hover:text-emerald-300 font-medium">
              got finds? sell them here →
            </Link>
          </div>
        )}

        {!loading && !error && items.length > 0 && (
          <>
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
              {visible.map((item) => {
                const scarcity = scarcityLabel(item);
                const photo = item.photos[0];
                const isAuction = item.saleFormat === "auction" && item.auction;
                const price = isAuction
                  ? (item.auction!.currentBid ?? item.auction!.startBid ?? item.price)
                  : item.price;
                const underComps = item.comps?.median != null && item.comps.median > price;
                return (
                  <Link
                    key={item.id}
                    href={`/marketplace/item/${item.id}`}
                    className="block break-inside-avoid group"
                  >
                    <div className={`relative w-full ${aspectFor(item.id)} overflow-hidden rounded-lg bg-zinc-900`}>
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={marketplacePhotoUrl(photo)}
                        alt={item.title}
                        loading="lazy"
                        referrerPolicy="no-referrer"
                        className="absolute inset-0 h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/10 to-black/30" />
                      {scarcity && (
                        <div className="absolute right-2 top-2 rounded-md bg-emerald-500 px-1.5 py-0.5 text-[11px] font-bold text-black shadow-lg">
                          {scarcity}
                        </div>
                      )}
                      {item.boosted && (
                        <div className="absolute left-2 top-2 rounded-md bg-black/70 px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-zinc-300 border border-zinc-700">
                          sponsored
                        </div>
                      )}
                      <div className="absolute inset-x-0 bottom-0 p-2.5">
                        {item.dropAt && new Date(item.dropAt).getTime() > Date.now() && (
                          <p className="mb-1"><DropCountdown dropAt={item.dropAt} compact /></p>
                        )}
                        <div className="flex items-baseline gap-1.5">
                          <span className="text-[15px] font-bold text-white">${price.toFixed(2)}</span>
                          {isAuction && (
                            <span className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wide text-amber-300">
                              <span className={`inline-block w-1.5 h-1.5 rounded-full ${item.auction!.ended ? "bg-zinc-500" : "bg-amber-400 animate-pulse"}`} />
                              {item.auction!.ended ? "ended" : (item.auction!.bidCount ?? 0) > 0 ? `${item.auction!.bidCount} bid${item.auction!.bidCount === 1 ? "" : "s"}` : "auction"}
                            </span>
                          )}
                          {underComps && (
                            <span className="text-[11px] text-zinc-400 line-through">${item.comps.median!.toFixed(2)}</span>
                          )}
                        </div>
                        <div className="mt-1 flex items-center gap-2 text-[11px] text-zinc-300">
                          {item.sellerName && (
                            <span className="text-zinc-300">@{item.sellerName.replace(/\s+/g, "").toLowerCase()}</span>
                          )}
                          {underComps && (
                            <span className="text-zinc-500">comps ${item.comps.median!.toFixed(2)}</span>
                          )}
                        </div>
                      </div>
                    </div>
                    <p className="mt-1.5 line-clamp-2 px-0.5 text-[12px] leading-snug text-zinc-300">
                      {item.title}
                    </p>
                  </Link>
                );
              })}
            </div>

            {!visible.length && (
              <p className="py-20 text-center text-sm text-zinc-500">nothing in this category yet — check back in a bit</p>
            )}
          </>
        )}
      </main>
    </div>
  );
}
