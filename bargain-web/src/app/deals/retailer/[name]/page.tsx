import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

function pretty(name: string): string {
  const map: Record<string, string> = {
    amazon: "Amazon", walmart: "Walmart", target: "Target", bestbuy: "Best Buy",
    best_buy: "Best Buy", home_depot: "Home Depot", homedepot: "Home Depot",
    lowes: "Lowe's", costco: "Costco", ebay: "eBay", newegg: "Newegg",
    woot: "Woot", bhphoto: "B&H Photo",
  };
  return map[name.toLowerCase()] || name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export async function generateMetadata({ params }: { params: Promise<{ name: string }> }): Promise<Metadata> {
  const { name } = await params;
  const retailer = pretty(decodeURIComponent(name));
  return {
    title: `${retailer} Deals — Today's Best ${retailer} Bargains | BargainHuntrs`,
    description: `Find today's best ${retailer} deals, discounts, and clearance items. Updated automatically throughout the day.`,
    alternates: { canonical: `/deals/retailer/${name}` },
  };
}

export default async function RetailerDealsPage({ params }: { params: Promise<{ name: string }> }) {
  const { name } = await params;
  const key = decodeURIComponent(name).toLowerCase();
  const retailer = pretty(key);
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, key);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">{retailer.toLowerCase()} finds</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Every tracked {retailer} markdown in one endless grid — the scan runs all day,
            so the grid never goes stale.
          </p>
          <ExploreDeals initialDeals={deals} mode="retailer" retailer={key} />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
