import type { Metadata } from "next";
import RetailersClient from "./RetailersClient";

export const dynamic = "force-static";

export const metadata: Metadata = {
  title: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
  description:
    "Browse deals from Amazon, Walmart, Target, Best Buy, and other retail sources. We check for price drops, extreme markdowns, and clearance deals on a recurring schedule.",
  alternates: { canonical: "/retailers" },
  openGraph: {
    type: "website",
    siteName: "BargainHuntrs",
    title: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
    description:
      "Browse deals from Amazon, Walmart, Target, Best Buy, and other retail sources. We check for price drops, extreme markdowns, and clearance deals on a recurring schedule.",
    url: "/retailers",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    site: "@bargain4huntrs",
    creator: "@bargain4huntrs",
    title: "Tracked Retailers — Live Deal Sources | BargainHuntrs",
    description:
      "Browse deals from Amazon, Walmart, Target, Best Buy, and other retail sources. We check for price drops, extreme markdowns, and clearance deals on a recurring schedule.",
    images: ["/og-image.png"],
  },
};

export default function RetailersPage() {
  return <RetailersClient />;
}
