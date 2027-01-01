import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Deals Over 50% Off — Half-Price & Better Bargains | BargainHuntrs",
  description: "Browse live deals at 50% off or better across Amazon, Walmart, and more. Half-price bargains updated continuously.",
  alternates: { canonical: "/deals/over-50-off" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Deals Over 50% Off — Half-Price & Better Bargains | BargainHuntrs",
    description: "Browse live deals at 50% off or better across Amazon, Walmart, and more. Half-price bargains updated continuously.",
    url: "/deals/over-50-off",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Deals Over 50% Off" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Deals Over 50% Off — Half-Price & Better Bargains | BargainHuntrs",
    description: "Browse live deals at 50% off or better across Amazon, Walmart, and more. Half-price bargains updated continuously.",
  },
};

export default async function Over50OffPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">half price or better</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Nothing under 50% off makes this grid. When something drops to half its tracked price, it lands here.
          </p>
          <ExploreDeals initialDeals={deals} mode="over50" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
