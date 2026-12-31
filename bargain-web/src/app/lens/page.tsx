import type { Metadata } from "next";
import LensClient from "./LensClient";

export const metadata: Metadata = {
  title: "The Lens — scan anything, know its worth | BargainHuntrs",
  description:
    "Type what you're looking at and the oracle answers with real sold comps: median price, typical range, and recent actual sales. Know what anything is worth before you pay a dime.",
};

export default function LensPage() {
  return <LensClient />;
}
