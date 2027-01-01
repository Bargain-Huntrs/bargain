import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Amazon Deals Today — Best Amazon Bargains & Discounts | BargainHuntrs",
  description: "Find today's best Amazon deals, discounts, and clearance items. Updated automatically throughout the day. Save up to 70% on Amazon with our deal scanner.",
  alternates: { canonical: "/deals/amazon-deals" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Amazon Deals Today — Best Amazon Bargains & Discounts | BargainHuntrs",
    description: "Find today's best Amazon deals, discounts, and clearance items. Updated automatically throughout the day. Save up to 70% on Amazon with our deal scanner.",
    url: "/deals/amazon-deals",
    images: [{ url: "/og-image.png", width: 1200, height: 630, alt: "Amazon Deals Today" }],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Amazon Deals Today — Best Amazon Bargains & Discounts | BargainHuntrs",
    description: "Find today's best Amazon deals, discounts, and clearance items. Updated automatically throughout the day. Save up to 70% on Amazon with our deal scanner.",
  },
};

export default async function AmazonDealsPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0, undefined, "amazon");
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">amazon finds</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            Every tracked Amazon markdown in one endless grid — scan runs all day, so the grid never goes stale.
          </p>
          <ExploreDeals initialDeals={deals} mode="retailer" retailer="amazon" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
