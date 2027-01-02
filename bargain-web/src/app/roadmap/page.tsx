import type { Metadata } from "next";
import RoadmapClient from "./RoadmapClient";
import FeedChrome from "@/components/FeedChrome";

export const metadata: Metadata = {
  title: "Feature Roadmap",
  description:
    "See what BargainHuntrs is building next — vote on feature requests and submit your own ideas.",
  alternates: { canonical: "/roadmap" },
  openGraph: {
    title: "Feature Roadmap | BargainHuntrs",
    description:
      "See what BargainHuntrs is building next — vote on feature requests and submit your own ideas.",
  },
};

export default function RoadmapPage() {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <FeedChrome />
      <RoadmapClient />
    </div>
  );
}
