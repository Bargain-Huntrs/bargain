import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Deals Under $10 — Cheapest Live Bargains Today | BargainHuntrs",
  description: "Browse live deals under $10 across Amazon, Walmart, and more. The cheapest tracked bargains, updated continuously.",
  alternates: { canonical: "/deals/under-10" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Deals Under $10 — Cheapest Live Bargains Today | BargainHuntrs",
    description: "Browse live deals under $10 across Amazon, Walmart, and more. The cheapest tracked bargains, updated continuously.",
    url: "/deals/under-10",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Deals Under $10" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Deals Under $10 — Cheapest Live Bargains Today | BargainHuntrs",
    description: "Browse live deals under $10 across Amazon, Walmart, and more. The cheapest tracked bargains, updated continuously.",
  },
};

export default async function Under10Page() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">under ten bucks</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Everything currently under $10 against tracked prices. Small prices, real savings — the impulse-buy aisle.
          </p>
          <ExploreDeals initialDeals={deals} mode="under10" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
