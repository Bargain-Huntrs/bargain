import type { Metadata } from "next";

// Fallback metadata for the /deals segment — the index page is a client
// component and can't export its own metadata; sibling pages that define
// metadata or generateMetadata override this.
export const metadata: Metadata = {
  title: "Live Deal Feed — Arbitrage Deals Updated Continuously",
  description:
    "Browse live discount deals, extreme markdowns, and clearance finds from major retail and affiliate deal feeds. Sorted by tracked savings — sign up free to save deals, build a watchlist, and enable deal alerts.",
  alternates: { canonical: "/deals" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Live Deal Feed — Arbitrage Deals Updated Continuously | BargainHuntrs",
    description:
      "Browse live discount deals, extreme markdowns, and clearance finds from major retail and affiliate deal feeds.",
    url: "/deals",
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Live Deal Feed — Arbitrage Deals Updated Continuously | BargainHuntrs",
    description:
      "Browse live discount deals, extreme markdowns, and clearance finds from major retail and affiliate deal feeds.",
  },
};

export default function DealsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
