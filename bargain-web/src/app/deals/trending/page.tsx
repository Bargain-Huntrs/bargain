import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
  description: "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
  alternates: { canonical: "/deals/trending" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
    description: "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
    url: "/deals/trending",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Trending Deals — Biggest Price Drops & Savings" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
    description: "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
  },
};

export default async function TrendingDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, undefined);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">what hunters are watching</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Ranked by what the community is actually liking right now — the finds people are jumping on, not just the biggest stickers.
          </p>
          <ExploreDeals initialDeals={deals} mode="trending" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
