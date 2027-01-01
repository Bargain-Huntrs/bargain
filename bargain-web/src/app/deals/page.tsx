import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Live Deal Feed — Arbitrage Deals Updated Continuously | BargainHuntrs",
  description:
    "Browse live discount deals, extreme markdowns, and clearance finds from major retail and affiliate deal feeds. Sorted by what hunters are actually watching.",
  alternates: { canonical: "/deals" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Live Deal Feed — Arbitrage Deals Updated Continuously | BargainHuntrs",
    description:
      "Browse live discount deals, extreme markdowns, and clearance finds from major retail and affiliate deal feeds.",
    url: "/deals",
  },
};

export default async function DealsIndexPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">the deal feed</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Every tracked markdown across every retailer we scan, ranked by what hunters
            are actually watching. Filter by category, scroll forever — new finds land all day.
          </p>
          <ExploreDeals initialDeals={deals} mode="trending" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
