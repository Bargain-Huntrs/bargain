import type { Metadata } from "next";
import TrendingDealsClient from "./TrendingDealsClient";

export const dynamic = "force-static";

export const metadata: Metadata = {
  title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
  description:
    "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
  alternates: { canonical: "/deals/trending" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
    description:
      "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
    url: "/deals/trending",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Trending Deals — Biggest Price Drops & Savings | BargainHuntrs",
    description:
      "See the biggest price drops and largest tracked dollar savings on the current deal feed.",
    images: ["/og-image.png"],
  },
};

export default function TrendingDealsPage() {
  return <TrendingDealsClient />;
}
