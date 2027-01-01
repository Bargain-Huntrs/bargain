"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import {
  getMarketplaceItem, createMarketplaceCheckout, marketplacePhotoUrl,
  startDmThread,
  type MarketplaceItem,
} from "@/lib/api";
import { authService } from "@/lib/authService";
import AuctionPanel from "@/components/marketplace/AuctionPanel";
import DropCountdown from "@/components/marketplace/DropCountdown";

export default function ItemPageClient({ id }: { id: string }) {
  const [item, setItem] = useState<MarketplaceItem | null>(null);
  const [missing, setMissing] = useState(false);
  const [photoIdx, setPhotoIdx] = useState(0);
  const [email, setEmail] = useState("");
  const [buying, setBuying] = useState(false);
  const [selectedVariant, setSelectedVariant] = useState<string | null>(null);
  const [buyError, setBuyError] = useState<string | null>(null);

  useEffect(() => {
    getMarketplaceItem(id).then((it) => {
      if (it) setItem(it);
      else setMissing(true);
    });
  }, [id]);

  async function buy() {
    if (item && (item.variants?.length ?? 0) > 0 && !selectedVariant) {
      setBuyError("Pick a variant first — size, color, whichever applies.");
      return;
    }
    if (!email || !email.includes("@")) {
      setBuyError("Enter your email — that's where your order confirmation goes.");
      return;
    }
    setBuying(true);
    setBuyError(null);
    try {
      const { checkoutUrl } = await createMarketplaceCheckout(id, email, 1, selectedVariant || undefined);
      window.location.href = checkoutUrl;
    } catch (e) {
      setBuyError(e instanceof Error ? e.message : "checkout failed");
      setBuying(false);
    }
  }

  if (missing) {
    return (
      <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
        <Header />
        <main className="max-w-3xl mx-auto px-4 py-24 text-center">
          <p className="text-xl text-[#9c9c9c]">This find is gone — one-of-one means exactly that.</p>
          <Link href="/marketplace" className="inline-block mt-4 text-emerald-400 hover:text-emerald-300">Back to the feed →</Link>
        </main>
        <Footer />
      </div>
    );
  }

  if (!item) {
    return (
      <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
        <Header />
        <main className="max-w-5xl mx-auto px-4 py-10">
          <div className="grid md:grid-cols-2 gap-8">
            <div className="aspect-square rounded-2xl bg-[#141414] animate-pulse" />
            <div className="space-y-4"><div className="h-8 bg-[#141414] rounded animate-pulse" /><div className="h-24 bg-[#141414] rounded animate-pulse" /></div>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  const sold = item.status === "sold" || item.quantity === 0;
  const isDropping = !!(item.dropAt && new Date(item.dropAt).getTime() > Date.now());
  const comps = item.comps;
  const hasComps = comps?.median != null;

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-5xl mx-auto px-4 py-10">
        <nav className="text-xs text-[#777] mb-6">
          <Link href="/marketplace" className="hover:text-emerald-400">Marketplace</Link>
          <span className="mx-2">/</span>
          <span className="text-[#aaa]">{item.title.slice(0, 60)}</span>
        </nav>

        <div className="grid md:grid-cols-2 gap-8">
          {/* photos — the 4-photo standard, real photos only */}
          <div>
            <div className="aspect-square rounded-2xl overflow-hidden bg-[#141414] border border-[#232323]">
              {item.photos?.length ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={marketplacePhotoUrl(item.photos[photoIdx])} alt={item.title} className="w-full h-full object-cover" />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-[#3a3a3a] text-6xl">◇</div>
              )}
            </div>
            {item.photos?.length > 1 && (
              <div className="flex gap-2 mt-3">
                {item.photos.map((p, i) => (
                  <button key={i} onClick={() => setPhotoIdx(i)}
                    className={`w-16 h-16 rounded-lg overflow-hidden border ${i === photoIdx ? "border-emerald-500" : "border-[#2a2a2a]"}`}>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={marketplacePhotoUrl(p)} alt="" className="w-full h-full object-cover" />
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* purchase column */}
          <div>
            {(item.inventoryType === "one_of_one" || item.quantity === 1) && (
              <span className="inline-block text-[11px] uppercase tracking-wider bg-emerald-500 text-black font-semibold px-2.5 py-1 rounded-full mb-3">
                1 available — one of one
              </span>
            )}
            <h1 className="text-2xl md:text-3xl font-bold leading-tight">{item.title}</h1>
            <p className="text-sm text-[#8a8a8a] mt-1 capitalize">{item.condition.replace(/_/g, " ")}{item.category ? ` · ${item.category}` : ""}</p>

            {isDropping && (
              <div className="mt-5">
                <DropCountdown dropAt={item.dropAt!} onLanded={() => window.location.reload()} />
              </div>
            )}
            {!isDropping && (item.saleFormat === "auction" ? (
              <div className="mt-5">
                <AuctionPanel itemId={item.id} comps={item.comps} />
              </div>
            ) : (
              <div className="mt-5 flex items-baseline gap-3">
                <span className="text-4xl font-bold">${item.price.toFixed(2)}</span>
                <span className="text-sm text-[#8a8a8a]">+ shipping at checkout</span>
              </div>
           ))}

            {/* the comps oracle — PUBLIC, radical transparency as the trust weapon */}
            {hasComps && (
              <div className="mt-4 rounded-xl border border-[#2a2a2a] bg-[#111111] p-4">
                <p className="text-[11px] uppercase tracking-wider text-[#9c9c9c] font-semibold">The oracle — real sold comps</p>
                <div className="mt-2 flex items-baseline gap-4">
                  <span className="text-lg font-semibold text-emerald-400">${comps.median!.toFixed(2)} median</span>
                  {comps.p25 != null && comps.p75 != null && (
                    <span className="text-sm text-[#9c9c9c]">${comps.p25.toFixed(2)} – ${comps.p75.toFixed(2)} typical range</span>
                  )}
                </div>
                <p className="text-xs text-[#777] mt-1">
                  Based on {comps.count ?? 0} actually-sold listings. Nobody else shows you this.
                </p>
              </div>
            )}

            {item.description && (
              <p className="mt-5 text-sm leading-relaxed text-[#c9c9c9] whitespace-pre-line">{item.description}</p>
            )}

            {/* trust row — the vision promises, on the page where money moves */}
            <div className="mt-6 grid grid-cols-3 gap-2 text-center">
              {[
                ["30-day returns", "any reason, always"],
                ["Human support", "answers in hours"],
                ["Tracked shipping", "2-day dispatch"],
              ].map(([t, s]) => (
                <div key={t} className="rounded-lg border border-[#232323] bg-[#101010] px-2 py-2.5">
                  <p className="text-[11px] font-semibold">{t}</p>
                  <p className="text-[10px] text-[#777] mt-0.5">{s}</p>
                </div>
              ))}
            </div>


            {/* talk to the hunter — deals start as conversations. Item type
                may not carry sellerId on older payloads; the button simply
                doesn't render then. */}
            {(item as { sellerId?: string | null; sellerName?: string | null }).sellerId && (
              <div className="mt-4 rounded-xl border border-[#232323] bg-[#101010] px-4 py-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-300 text-sm font-black">
                      {((item as { sellerName?: string | null }).sellerName || "h").charAt(0).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <Link href={`/hunters/${(item as { sellerId?: string }).sellerId}`} className="truncate text-sm font-bold hover:text-emerald-300 transition-colors">{(item as { sellerName?: string | null }).sellerName || "the hunter"}</Link>
                      <p className="text-[10px] text-[#777]">partner seller · usually answers fast</p>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
                      if (!t) { window.location.href = "/login?next=/marketplace/item/" + item.id; return; }
                      const first = window.prompt("ask about this find:");
                      if (!first || !first.trim()) return;
                      startDmThread(t, (item as { sellerId?: string }).sellerId!, first.trim(), item.id)
                        .then((res) => { window.location.href = "/messages/" + res.threadId; })
                        .catch(() => {});
                    }}
                    className="shrink-0 rounded-full border border-emerald-500/40 px-4 py-2 text-xs font-bold text-emerald-300 hover:bg-emerald-500/10 transition-colors"
                  >
                    message
                  </button>
                </div>
              </div>
            )}

            {!isDropping && item.saleFormat !== "auction" && (!sold ? (
              <div className="mt-6">
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="your email for order updates"
                  className="w-full rounded-xl bg-[#141414] border border-[#2a2a2a] px-4 py-3 text-sm focus:outline-none focus:border-emerald-500"
                />
                {(item.variants?.length ?? 0) > 0 && (
                  <div className="mb-3">
                    <p className="text-xs text-[#999] mb-1.5">pick one{selectedVariant ? "" : " — required"}:</p>
                    <div className="flex flex-wrap gap-2">
                      {(item.variants || []).map((v, vi) => {
                        const out = (v.quantity ?? 0) <= 0;
                        return (
                          <button key={vi} type="button" disabled={out}
                            onClick={() => setSelectedVariant(v.label)}
                            className={`rounded-lg border px-3 py-1.5 text-xs transition ${selectedVariant === v.label ? "border-emerald-500 bg-emerald-950/40 text-emerald-300 font-bold" : out ? "border-[#222] text-[#555] line-through" : "border-[#2c2c2c] text-[#b9b9b9] hover:border-[#4a4a4a]"}`}>
                            {v.label}{v.price != null && v.price !== item.price ? ` · $${Number(v.price).toFixed(2)}` : ""}{out ? " — gone" : ""}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
                {buyError && <p className="text-xs text-red-400 mt-2">{buyError}</p>}
                <button
                  onClick={buy}
                  disabled={buying}
                  className="mt-3 w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3.5 text-base transition-colors disabled:opacity-50"
                >
                  {buying ? "Opening secure checkout…" : "Buy it now"}
                </button>
                <p className="text-[11px] text-[#666] mt-2 text-center">Secure checkout by Stripe · sold by a BargainHuntrs partner · <a href="/terms" className="underline underline-offset-2">terms of sale</a></p>
              </div>
            ) : (
              <div className="mt-6 rounded-xl border border-[#2a2a2a] bg-[#111] px-4 py-4 text-center text-[#9c9c9c]">
                Sold — one-of-one means exactly that.
              </div>
            ))}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
