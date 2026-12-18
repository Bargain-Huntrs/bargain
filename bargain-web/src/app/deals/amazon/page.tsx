import type { Metadata } from "next";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 3600;

export const metadata: Metadata = {
  title: "Amazon Deals — Today's Best Amazon Bargains | BargainHuntrs",
  description:
    "Find today's best Amazon deals, discounts, and clearance items. Updated automatically throughout the day.",
  // /deals/amazon-deals is the canonical Amazon landing page (richer content:
  // FAQ + related links) — consolidate to avoid competing duplicates.
  alternates: { canonical: "/deals/amazon-deals" },
  openGraph: {
    title: "Amazon Deals — Today's Best Amazon Bargains | BargainHuntrs",
    description:
      "Find today's best Amazon deals, discounts, and clearance items. Updated automatically throughout the day.",
    url: "/deals/amazon",
  },
};

function discountPercent(deal: ArbitrageDeal): number {
  if (deal.historical_avg && deal.historical_avg > deal.buy_price) {
    return Math.round((1 - deal.buy_price / deal.historical_avg) * 100);
  }
  if (deal.original_buy_price && deal.original_buy_price > deal.buy_price) {
    return Math.round((1 - deal.buy_price / deal.original_buy_price) * 100);
  }
  return 0;
}

function timeAgo(detectedAt: string): string {
  const diff = Date.now() - new Date(detectedAt).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export default async function AmazonDealsPage() {
  let deals: ArbitrageDeal[] = [];
  let error = "";
  try {
    const data = await getPublicDeals(100, 0);
    deals = data.filter(
      (d) => !d.retailer || d.retailer.toLowerCase() === "amazon"
    );
  } catch (err) {
    error = err instanceof Error ? err.message : "Failed to load deals";
  }

  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />

      <main className="flex-1 px-6 py-10">
        <div className="mx-auto max-w-5xl">
          <Link
            href="/deals"
            className="text-sm text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-300"
          >
            ← Back to all deals
          </Link>

          <h1 className="mt-4 text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50">
            Amazon Deals
          </h1>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            Today&apos;s best Amazon bargains, discounts, and clearance items.
            Updated automatically throughout the day as our scanners find new
            opportunities.
          </p>

          {error ? (
            <div className="mt-8 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
              {error}
            </div>
          ) : deals.length === 0 ? (
            <div className="mt-12 text-center">
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                No Amazon deals available right now. Check back soon — our
                scanners update throughout the day.
              </p>
            </div>
          ) : (
            <>
              <p className="mt-6 text-sm text-zinc-500 dark:text-zinc-400">
                {deals.length} Amazon deal{deals.length !== 1 ? "s" : ""}
              </p>
              <AffiliateDisclosure className="mt-1" />
              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
                {deals.map((deal) => {
                  const discount = discountPercent(deal);
                  return (
                    <Link
                      key={deal.id}
                      href={`/deals/${deal.id}`}
                      className="group flex flex-col overflow-hidden rounded-xl border border-zinc-200 bg-white transition-all hover:border-zinc-300 hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700"
                    >
                      <div className="relative aspect-square w-full bg-zinc-50 dark:bg-zinc-800 overflow-hidden">
                        {deal.image_url ? (
                          <img
                            src={deal.image_url}
                            alt={deal.title}
                            className="h-full w-full object-cover transition-transform group-hover:scale-105" loading="lazy" decoding="async" />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center text-4xl">
                            🏷️
                          </div>
                        )}
                        {discount > 0 && (
                          <div className="absolute top-2 left-2 rounded-md bg-red-500 px-2 py-1 text-xs font-bold text-white shadow-sm">
                            {discount}% OFF
                          </div>
                        )}
                      </div>

                      <div className="flex flex-1 flex-col p-3">
                        <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-50 line-clamp-2 mb-2">
                          {deal.title}
                        </h3>
                        <div className="flex items-baseline gap-2 mt-auto">
                          <span className="text-lg font-bold text-zinc-900 dark:text-zinc-50">
                            ${deal.buy_price.toFixed(2)}
                          </span>
                          {deal.historical_avg && deal.historical_avg > deal.buy_price && (
                            <span className="text-xs text-zinc-400 line-through">
                              ${deal.historical_avg.toFixed(2)}
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-zinc-400 dark:text-zinc-500">
                          {timeAgo(deal.detected_at)}
                        </p>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </main>

      <Footer />
    </div>
  );
}
