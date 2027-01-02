"use client";

import ListingGenerator from "@/components/tools/ListingGenerator";
import FeedChrome from "@/components/FeedChrome";

export default function ListingGeneratorPage() {
  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <FeedChrome />
      <main className="flex-1">
        <ListingGenerator />
      </main>
    </div>
  );
}
