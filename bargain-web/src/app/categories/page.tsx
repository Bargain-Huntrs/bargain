import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";
import ExploreDeals from "@/components/ExploreDeals";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

export const revalidate = 900;

export const metadata: Metadata = {
  title: "Deal Categories — Browse Deals by Category | BargainHuntrs",
  description:
    "Browse deals by category — kitchen, electronics, outdoor, toys, and more. Every tracked markdown, filterable in one tap.",
  alternates: { canonical: "/categories" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Deal Categories — Browse Deals by Category | BargainHuntrs",
    description:
      "Browse deals by category — kitchen, electronics, outdoor, toys, and more.",
    url: "/categories",
  },
};

export default async function CategoriesPage() {
  let deals: ArbitrageDeal[] = [];
  try {
    deals = await getPublicDeals(40, 0);
  } catch { /* grid hydrates client-side on the scroll sentinel */ }

  return (
    <div className="dark flex flex-col min-h-full bg-zinc-950 text-zinc-100">
      <Header />
      <main className="flex-1 px-3 sm:px-4 pb-16 pt-4">
        <div className="mx-auto max-w-7xl">
          <h1 className="px-1 text-xl font-bold tracking-tight sm:text-2xl">every category, one feed</h1>
          <p className="mb-2 mt-1 max-w-2xl px-1 text-[13px] leading-relaxed text-zinc-400">
            The pills up top are the categories — tap one and the grid becomes that aisle.
            No dead-end category pages, just the feed wearing a filter.
          </p>
          <ExploreDeals initialDeals={deals} mode="trending" />
          <AffiliateDisclosure />
        </div>
      </main>
      <Footer />
    </div>
  );
}
