import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Clearance Deals — Best Clearance Sales Online | BargainHuntrs",
  description: "Find the best clearance deals and clearance sales from Amazon, Walmart, Target, and more. Save up to 80% on clearance items. Updated daily.",
  alternates: { canonical: "/deals/clearance" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Clearance Deals — Best Clearance Sales Online | BargainHuntrs",
    description: "Find the best clearance deals and clearance sales from Amazon, Walmart, Target, and more. Save up to 80% on clearance items. Updated daily.",
    url: "/deals/clearance",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Clearance Deals" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Clearance Deals — Best Clearance Sales Online | BargainHuntrs",
    description: "Find the best clearance deals and clearance sales from Amazon, Walmart, Target, and more. Save up to 80% on clearance items. Updated daily.",
  },
};

export default async function ClearanceDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, undefined);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">deep-cut clearance</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Only the serious markdowns — 40% off or deeper against tracked prices. When retailers dump stock, it lands here.
          </p>
          <ExploreDeals initialDeals={deals} mode="clearance" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
