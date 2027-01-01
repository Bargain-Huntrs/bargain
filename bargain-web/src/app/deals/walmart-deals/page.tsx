import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Walmart Deals & Clearance — Today's Best Walmart Bargains | BargainHuntrs",
  description: "Find today's best Walmart deals and clearance items. Save up to 70% at Walmart with our deal scanner. Updated automatically throughout the day.",
  alternates: { canonical: "/deals/walmart-deals" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Walmart Deals & Clearance — Today's Best Walmart Bargains | BargainHuntrs",
    description: "Find today's best Walmart deals and clearance items. Save up to 70% at Walmart with our deal scanner. Updated automatically throughout the day.",
    url: "/deals/walmart-deals",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Walmart Deals & Clearance" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Walmart Deals & Clearance — Today's Best Walmart Bargains | BargainHuntrs",
    description: "Find today's best Walmart deals and clearance items. Save up to 70% at Walmart with our deal scanner. Updated automatically throughout the day.",
  },
};

export default async function WalmartDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, "walmart");
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">walmart finds</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Walmart's rollback and clearance feed, scanned continuously — the grid updates as new markdowns land.
          </p>
          <ExploreDeals initialDeals={deals} mode="retailer" retailer="walmart" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
