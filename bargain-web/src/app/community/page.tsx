import type { Metadata } from "next";
import CommunityFeed from "@/components/CommunityFeed";
import FeedChrome from "@/components/FeedChrome";

export const metadata: Metadata = {
  title: "Community Deals",
  description:
    "Deals and finds shared by the BargainHuntrs community — vote up the best, discuss, and post your own. No account needed.",
  alternates: { canonical: "/community" },
  openGraph: {
    title: "Community Deals | BargainHuntrs",
    description:
      "Deals and finds shared by the BargainHuntrs community — vote up the best, discuss, and post your own.",
  },
};

export default function CommunityPage() {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <FeedChrome />
      <CommunityFeed />
    </div>
  );
}
