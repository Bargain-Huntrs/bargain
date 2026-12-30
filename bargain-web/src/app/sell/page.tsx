import type { Metadata } from "next";
import SellLandingClient from "./SellLandingClient";

export const metadata: Metadata = {
  title: "Sell on BargainHuntrs — 4 photos, we price it, you keep 90%",
  description:
    "No store to build. No monthly rent. No listing fees. Snap 4 photos, our comps engine prices your find against real sold data, and the feed brings buyers to you. You keep 90% of every sale.",
};

export const revalidate = 3600;

export default function SellPage() {
  return <SellLandingClient />;
}
