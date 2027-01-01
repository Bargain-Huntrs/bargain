import type { Metadata } from "next";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import { getPublicDeals } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
  description:
    "Every retailer BargainHuntrs scans for deals, ranked by live markdown count. Tap through to an endless feed of that retailer's best finds.",
  alternates: { canonical: "/retailers" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
    description:
      "Every retailer BargainHuntrs scans for deals, ranked by live markdown count.",
    url: "/retailers",
  },
};

function pretty(name: string): string {
  const map: Record<string, string> = {
    amazon: "Amazon", walmart: "Walmart", target: "Target", bestbuy: "Best Buy",
    best_buy: "Best Buy", home_depot: "Home Depot", homedepot: "Home Depot",
    lowes: "Lowe's", costco: "Costco", ebay: "eBay", newegg: "Newegg",
    woot: "Woot", bhphoto: "B&H Photo",
  };
  return map[name.toLowerCase()] || name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export default async function RetailersPage() {
  /* data-driven hub — the retailers listed are the ones with live deals right
   * now, never a dead link. each card opens that retailer's explore lens. */
  const counts = new Map<string, number>();
  const sampleImages = new Map<string, string>();
  try {
    for (const offset of [0, 40, 80]) {
      const batch = await getPublicDeals(40, offset);
      if (!batch.length) break;
      for (const d of batch) {
        const r = (d.retailer || "").toLowerCase();
        if (!r) continue;
        counts.set(r, (counts.get(r) || 0) + 1);
        if (!sampleImages.has(r) && d.image_url) sampleImages.set(r, d.image_url);
      }
      if (batch.length < 40) break;
    }
  } catch { /* hub still renders, just empty */ }

  const retailers = [...counts.entries()].sort((a, b) => b[1] - a[1]);

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">retailers we scan</h1>
          <p className="mb-4 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Every source the deal scanner watches, ranked by live markdown count.
            Tap one — the feed becomes that store.
          </p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {retailers.map(([key, count]) => (
              <Link
                key={key}
                href={`/deals/retailer/${encodeURIComponent(key)}`}
                className="group relative overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900 transition-colors hover:border-zinc-600"
              >
                {sampleImages.get(key) && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={sampleImages.get(key)}
                    alt=""
                    referrerPolicy="no-referrer"
                    className="absolute inset-0 h-full w-full object-cover opacity-20 transition-opacity group-hover:opacity-30"
                  />
                )}
                <div className="relative flex items-end justify-between p-5">
                  <div>
                    <div className="text-lg font-bold">{pretty(key)}</div>
                    <div className="mt-0.5 text-[12px] text-zinc-400">
                      {count} live markdown{count === 1 ? "" : "s"} right now
                    </div>
                  </div>
                  <div className="text-[11px] uppercase tracking-widest text-zinc-500 transition-colors group-hover:text-zinc-300">
                    open the feed →
                  </div>
                </div>
              </Link>
            ))}
          </div>
          {!retailers.length && (
            <p className="py-20 text-center text-sm text-zinc-500">scanner is warming up — check back in a bit</p>
          )}
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
