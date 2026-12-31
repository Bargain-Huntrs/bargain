import type { Metadata } from "next";
import HomeFeed from "@/app/HomeFeed";
import { stringifyJsonLd } from "@/lib/jsonld";

export const metadata: Metadata = {
  title: "BargainHuntrs — the future of shopping is a feed",
  description:
    "Real finds from real hunters, priced against real sold comps shown openly. 30-day returns, any reason. Sellers keep 90% — no rent, no listing fees, ever.",
  alternates: { canonical: "/" },
  openGraph: {
    title: "BargainHuntrs — the future of shopping is a feed",
    description:
      "Real finds from real hunters, priced against real sold comps shown openly. 30-day returns, any reason. Sellers keep 90% — no rent, no listing fees, ever.",
    url: "/",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "BargainHuntrs — Find It, Flip It, Profit",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "BargainHuntrs — the future of shopping is a feed",
    description:
      "Real finds from real hunters, priced against real sold comps shown openly. 30-day returns, any reason. Sellers keep 90% — no rent, no listing fees, ever.",
    images: ["/og-image.png"],
  },
};

// Organization + WebSite entity JSON-LD lives in layout.tsx so it renders
// sitewide; only the homepage-specific ItemList stays here.
const dealsJsonLd = {
  "@context": "https://schema.org",
  "@type": "ItemList",
  name: "Today's Top Deals",
  url: "https://www.bargainhuntrs.com",
  description:
    "Live discount deals and extreme markdowns from major retail sources, updated throughout the day.",
};

export default function HomePage() {
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: stringifyJsonLd(dealsJsonLd) }}
      />
      <HomeFeed />
    </>
  );
}
// Auto-deploy test: Sun Aug 30 17:11:31 PDT 2026
