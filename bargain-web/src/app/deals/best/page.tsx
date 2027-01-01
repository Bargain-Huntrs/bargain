import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Best Deals This Week — Biggest Tracked Savings | BargainHuntrs",
  description: "Find the best deals this week on Amazon, Walmart, and more. Updated regularly with the largest tracked savings opportunities.",
  alternates: { canonical: "/deals/best" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Best Deals This Week — Biggest Tracked Savings | BargainHuntrs",
    description: "Find the best deals this week on Amazon, Walmart, and more. Updated regularly with the largest tracked savings opportunities.",
    url: "/deals/best",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Best Deals This Week" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Best Deals This Week — Biggest Tracked Savings | BargainHuntrs",
    description: "Find the best deals this week on Amazon, Walmart, and more. Updated regularly with the largest tracked savings opportunities.",
  },
};

export default async function BestDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, undefined);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">best deals right now</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            The biggest tracked dollar savings across every retailer we scan, ranked by how much you actually save. New finds drop every day.
          </p>
          <ExploreDeals initialDeals={deals} mode="best" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
