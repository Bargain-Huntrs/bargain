"use client";

import ProfitCalculator from "@/components/tools/ProfitCalculator";
import FeedChrome from "@/components/FeedChrome";

export default function ProfitCalculatorPage() {
  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <FeedChrome />
      <main className="flex-1">
        <ProfitCalculator />
      </main>
    </div>
  );
}
