import type { Metadata } from "next";
import MarketplaceBrowseClient from "./MarketplaceBrowseClient";

export const metadata: Metadata = {
  title: "The Marketplace — BargainHuntrs",
  description:
    "Feed-first shopping. Real finds from real hunters — every price validated against real sold comps, shown publicly. 30-day returns, always.",
};

// The feed moves fast — short ISR keeps first-hit HTML fresh.
export const revalidate = 300;

export default function MarketplacePage() {
  return <MarketplaceBrowseClient />;
}
