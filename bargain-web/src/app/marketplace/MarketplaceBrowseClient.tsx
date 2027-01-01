"use client";

import { useEffect, useState } from "react";
import DropCountdown from "@/components/marketplace/DropCountdown";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { browseMarketplace, marketplacePhotoUrl, type MarketplaceItem } from "@/lib/api";

function scarcityLabel(item: MarketplaceItem): string | null {
  if (item.inventoryType === "one_of_one" || item.quantity === 1) return "1 available";
  if (item.quantity <= 3) return `${item.quantity} left`;
  return null;
}

function conditionLabel(c: string): string {
  const map: Record<string, string> = {
    new: "New", like_new: "Like new", good: "Good", fair: "Fair", for_parts: "For parts",
  };
  return map[c] || c;
}

export default function MarketplaceBrowseClient() {
  const [items, setItems] = useState<MarketplaceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    browseMarketplace()
      .then(setItems)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-6xl mx-auto px-4 py-10">
        <div className="mb-8">
          <h1 className="text-3xl md:text-4xl font-bold tracking-tight">The Marketplace</h1>
          <p className="text-sm md:text-base text-[#9c9c9c] mt-2 max-w-2xl">
            Real finds from real hunters. Every price validated against actual sold comps —
            and we show you the data. 30-day returns on everything, no exceptions.
          </p>
        </div>

        {loading && (
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="rounded-2xl bg-[#141414] border border-[#232323] aspect-[3/4] animate-pulse" />
            ))}
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">
            The feed failed to load — {error}
          </div>
        )}

        {!loading && !error && items.length === 0 && (
          <div className="text-center py-20">
            <p className="text-lg text-[#9c9c9c]">The feed is being stocked by founding hunters right now.</p>
            <Link href="/sell" className="inline-block mt-4 text-emerald-400 hover:text-emerald-300 font-medium">
              Got finds? Sell them here →
            </Link>
          </div>
        )}

        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {items.map((item) => {
            const scarcity = scarcityLabel(item);
            const photo = item.photos?.[0];
            return (
              <Link
                key={item.id}
                href={`/marketplace/item/${item.id}`}
                className="group rounded-2xl bg-[#141414] border border-[#232323] overflow-hidden hover:border-emerald-500/50 transition-colors"
              >
                <div className="relative aspect-square bg-[#1a1a1a]">
                  {photo ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={marketplacePhotoUrl(photo)}
                      alt={item.title}
                      className="w-full h-full object-cover group-hover:scale-[1.02] transition-transform"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center text-[#3a3a3a] text-4xl">◇</div>
                  )}
                  {item.boosted && (
                    <span className="absolute top-2 left-2 text-[10px] uppercase tracking-wider bg-[#000000aa] text-[#c9c9c9] px-2 py-0.5 rounded-full border border-[#333]">
                      Sponsored
                    </span>
                  )}
                  {scarcity && (
                    <span className="absolute top-2 right-2 text-[10px] uppercase tracking-wider bg-emerald-500 text-black font-semibold px-2 py-0.5 rounded-full">
                      {scarcity}
                    </span>
                  )}
                </div>
                <div className="p-3">
                  {item.dropAt && new Date(item.dropAt).getTime() > Date.now() && (
                    <p className="mb-1"><DropCountdown dropAt={item.dropAt} compact /></p>
                  )}
                  <p className="text-sm font-medium leading-snug line-clamp-2 min-h-[2.5rem]">{item.title}</p>
                  <div className="mt-2 flex items-end justify-between">
                    {item.saleFormat === "auction" && item.auction ? (
                      <span className="flex items-center gap-1.5">
                        <span className={`inline-block w-1.5 h-1.5 rounded-full ${item.auction.ended ? "bg-[#555]" : "bg-amber-400 animate-pulse"}`} />
                        <span className="text-lg font-bold">${(item.auction.currentBid ?? item.auction.startBid ?? item.price).toFixed(2)}</span>
                        <span className="text-[10px] text-amber-300/80 font-semibold uppercase tracking-wide">
                          {item.auction.ended ? "ended" : (item.auction.bidCount ?? 0) > 0 ? `${item.auction.bidCount} bid${item.auction.bidCount === 1 ? "" : "s"}` : "auction"}
                        </span>
                      </span>
                    ) : (
                      <span className="text-lg font-bold">${item.price.toFixed(2)}</span>
                    )}
                    <span className="text-[10px] text-[#777] uppercase tracking-wide">{conditionLabel(item.condition)}</span>
                  </div>
                  {item.comps?.median != null && (
                    <p className="text-[11px] text-[#8a8a8a] mt-1">
                      comps median ${item.comps.median.toFixed(2)} · {item.comps.count ?? 0} sold
                    </p>
                  )}
                </div>
              </Link>
            );
          })}
        </div>
      </main>
      <Footer />
    </div>
  );
}
