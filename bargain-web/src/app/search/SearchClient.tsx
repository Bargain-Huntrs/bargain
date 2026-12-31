"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { searchMarketplace, marketplacePhotoUrl, type SearchResults } from "@/lib/api";

function discountPct(buy: number | null | undefined, avg: number | null | undefined): number | null {
  if (!buy || !avg || avg <= 0) return null;
  const d = Math.round((1 - buy / avg) * 100);
  return d > 0 ? d : null;
}

export default function SearchClient() {
  const params = useSearchParams();
  const router = useRouter();
  const q = (params.get("q") || "").trim();
  const [input, setInput] = useState(q);
  const [results, setResults] = useState<SearchResults | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setInput(q);
    if (q.length < 2) { setResults(null); return; }
    setLoading(true); setError(null);
    searchMarketplace(q)
      .then(setResults)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [q]);

  function submit(e?: React.FormEvent) {
    e?.preventDefault();
    const term = input.trim();
    if (term.length >= 2) router.push(`/search?q=${encodeURIComponent(term)}`);
  }

  const empty = results && results.counts.items === 0 && results.counts.deals === 0;

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-3xl mx-auto px-4 py-8">
        <form onSubmit={submit} className="flex gap-2 mb-8">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="search everything — air fryer, jordan 4, dyson…"
            className="flex-1 rounded-xl bg-[#141414] border border-[#2a2a2a] px-4 py-3 text-sm focus:outline-none focus:border-emerald-500"
            autoFocus
          />
          <button type="submit" className="rounded-xl bg-emerald-500 px-5 text-sm font-bold text-black hover:bg-emerald-400">
            search
          </button>
        </form>

        {loading && <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">{[0,1,2,3,4,5].map((i) => <div key={i} className="aspect-square rounded-2xl bg-[#141414] animate-pulse" />)}</div>}
        {error && <p className="text-red-400 text-sm">{error}</p>}

        {empty && (
          <div className="rounded-2xl border border-[#232323] bg-[#111] p-8 text-center">
            <p className="text-[#9c9c9c] text-sm">nothing matches &ldquo;{results.query}&rdquo; yet — the feed adds inventory daily.</p>
            <Link href="/" className="inline-block mt-4 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400">browse the feed</Link>
          </div>
        )}

        {results && results.counts.items > 0 && (
          <>
            <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">hunter finds — one-of-ones, they sell once</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-10">
              {results.items.map((item) => (
                <Link key={item.id} href={`/marketplace/item/${item.id}`}
                  className="group rounded-2xl overflow-hidden border border-[#232323] bg-[#111] hover:border-emerald-500/40 transition">
                  <div className="aspect-square bg-[#0d0d0d] relative">
                    {item.photos?.[0] && (
                      <img src={marketplacePhotoUrl(item.photos[0])} alt={item.title} className="h-full w-full object-cover" loading="lazy" />
                    )}
                    {item.quantity === 1 && (
                      <span className="absolute top-2 left-2 rounded-full bg-black/70 px-2 py-0.5 text-[10px] font-bold text-amber-300">only one</span>
                    )}
                  </div>
                  <div className="p-3">
                    <p className="text-xs font-semibold truncate">{item.title}</p>
                    <p className="text-sm font-bold text-emerald-400 mt-1">${item.price.toFixed(2)}</p>
                  </div>
                </Link>
              ))}
            </div>
          </>
        )}

        {results && results.counts.deals > 0 && (
          <>
            <h2 className="text-sm font-bold uppercase tracking-wider text-[#888] mb-3">deal engine — live markdowns at the big retailers</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {results.deals.map((deal) => {
                const pct = discountPct(deal.buy_price, deal.historical_avg);
                return (
                  <a key={deal.id} href={deal.buy_url || "#"} target="_blank" rel="noopener noreferrer sponsored"
                    className="group rounded-2xl overflow-hidden border border-[#232323] bg-[#111] hover:border-emerald-500/40 transition">
                    <div className="aspect-square bg-white relative">
                      {deal.image_url && (
                        <img src={deal.image_url} alt={deal.title} className="h-full w-full object-contain p-3" loading="lazy" />
                      )}
                      {pct && (
                        <span className="absolute top-2 left-2 rounded-full bg-red-500 px-2 py-0.5 text-[10px] font-bold text-white">-{pct}%</span>
                      )}
                    </div>
                    <div className="p-3">
                      <p className="text-xs font-semibold line-clamp-2 leading-snug">{deal.title}</p>
                      <div className="flex items-baseline gap-2 mt-1">
                        <p className="text-sm font-bold text-emerald-400">${deal.buy_price?.toFixed(2)}</p>
                        {deal.historical_avg && (
                          <p className="text-[11px] text-[#666] line-through">${deal.historical_avg.toFixed(2)}</p>
                        )}
                      </div>
                      {deal.retailer && <p className="text-[10px] text-[#777] mt-1 capitalize">{deal.retailer.replace(/_/g, " ")}</p>}
                    </div>
                  </a>
                );
              })}
            </div>
            <p className="text-[11px] text-[#666] mt-4">retailer links are partner links — we may earn a commission, never changes the price you pay.</p>
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}
