"use client";

import RealEstateCalculator from "@/components/tools/RealEstateCalculator";
import FeedChrome from "@/components/FeedChrome";

export default function RealEstateCalculatorPage() {
  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <FeedChrome />
      <main className="flex-1">
        <RealEstateCalculator />
      </main>
    </div>
  );
}
