import type { Metadata } from "next";
import HunterProfileClient from "./HunterProfileClient";

export const metadata: Metadata = {
  title: "Hunter profile | BargainHuntrs",
  description: "A hunter's finds, ratings and track record.",
};

export default function HunterProfilePage() {
  return <HunterProfileClient />;
}
