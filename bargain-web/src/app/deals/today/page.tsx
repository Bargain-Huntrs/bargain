import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Today's Best Deals — Daily Deals Updated Hourly | BargainHuntrs",
  description: "Find the best deals today across Amazon, Walmart, and more. Today's top deals with savings percentages, retailer names, and affiliate links. Updated hourly.",
  alternates: { canonical: "/deals/today" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Today's Best Deals — Daily Deals Updated Hourly | BargainHuntrs",
    description: "Find the best deals today across Amazon, Walmart, and more. Today's top deals with savings percentages, retailer names, and affiliate links. Updated hourly.",
    url: "/deals/today",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Today's Best Deals" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Today's Best Deals — Daily Deals Updated Hourly | BargainHuntrs",
    description: "Find the best deals today across Amazon, Walmart, and more. Today's top deals with savings percentages, retailer names, and affiliate links. Updated hourly.",
  },
};

export default async function TodayDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, undefined);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">today's freshest finds</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Everything the scanner caught in the last day or two, newest first. The good ones go fast — this is the first look.
          </p>
          <ExploreDeals initialDeals={deals} mode="today" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
