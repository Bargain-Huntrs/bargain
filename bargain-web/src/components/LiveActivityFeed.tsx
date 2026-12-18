"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { getPublicDeals, type ArbitrageDeal } from "@/lib/api";

// ─── Helpers ───────────────────────────────────────────────────────────────

const RETAILER_LABELS: Record<string, string> = {
  amazon: "Amazon",
  home_depot: "Home Depot",
  ace_hardware: "Ace Hardware",
  ace: "Ace Hardware",
  corsair: "Corsair",
  walmart: "Walmart",
  target: "Target",
  best_buy: "Best Buy",
  bestbuy: "Best Buy",
  costco: "Costco",
  lowes: "Lowe's",
  ebay: "eBay",
  ador: "ADOR",
  eufy: "Eufy",
  belkin: "Belkin",
  lenovo: "Lenovo",
  abebooks: "AbeBooks",
  barkbox: "BarkBox",
  golf_partner: "GOLF Partner",
  umbra: "Umbra",
  wine_express: "Wine Express",
  namecheap: "Namecheap",
  envato: "Envato",
  invideo: "InVideo",
  canva: "Canva",
  overstock: "Overstock",
  bhphoto: "B&H Photo",
  woot: "Woot",
  newegg: "Newegg",
  adorama: "Adorama",
  monoprice: "Monoprice",
};

function retailerLabel(retailer?: string): string {
  if (!retailer) return "Amazon";
  return RETAILER_LABELS[retailer.toLowerCase()] ||
    retailer.charAt(0).toUpperCase() + retailer.slice(1).replace(/_/g, " ");
}

function truncate(s: string, n: number): string {
  if (s.length <= n) return s;
  return s.slice(0, n).trimEnd() + "…";
}

function discountPercent(deal: ArbitrageDeal): number {
  if (deal.historical_avg && deal.historical_avg > deal.buy_price) {
    return Math.round((1 - deal.buy_price / deal.historical_avg) * 100);
  }
  if (deal.original_buy_price && deal.original_buy_price > deal.buy_price) {
    return Math.round((1 - deal.buy_price / deal.original_buy_price) * 100);
  }
  return 0;
}

function timeAgo(iso?: string): string {
  if (!iso) return "recently";
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (seconds < 60) return `${Math.max(1, seconds)}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

interface ActivityNotification {
  icon: string;
  message: string;
  timeAgo: string;
}

function buildNotification(deal: ArbitrageDeal): ActivityNotification {
  const title = truncate(deal.title, 40);
  const discount = discountPercent(deal);
  const retailer = retailerLabel(deal.retailer);
  const when = timeAgo(deal.detected_at);

  if (deal.historical_avg && deal.historical_avg > deal.buy_price) {
    return {
      icon: "🔥",
      message: `Price drop spotted: ${title} for $${deal.buy_price.toFixed(0)} (reference $${deal.historical_avg.toFixed(0)})`,
      timeAgo: when,
    };
  }
  if (discount > 0) {
    return {
      icon: "🏷️",
      message: `${discount}% off spotted: ${title} — now $${deal.buy_price.toFixed(0)}`,
      timeAgo: when,
    };
  }
  return {
    icon: "📦",
    message: `New deal spotted: ${title} at ${retailer} for $${deal.buy_price.toFixed(0)}`,
    timeAgo: when,
  };
}

// ─── Component ─────────────────────────────────────────────────────────────

export default function LiveActivityFeed() {
  const [deals, setDeals] = useState<ArbitrageDeal[]>([]);
  const [current, setCurrent] = useState<ActivityNotification | null>(null);
  const [visible, setVisible] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const indexRef = useRef(0);

  // Fetch deals on mount (fail silently — this is supplemental site activity)
  useEffect(() => {
    let cancelled = false;
    getPublicDeals(20, 0)
      .then((data) => {
        if (cancelled || !data || data.length === 0) return;
        setDeals(data);
      })
      .catch(() => {
        // Non-critical; do nothing
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Build a shuffled queue of notifications from the deals
  const queue = useMemo<ActivityNotification[]>(() => {
    if (deals.length === 0) return [];
    return deals.map((d) => buildNotification(d));
  }, [deals]);

  // Cycle through notifications
  useEffect(() => {
    if (dismissed || queue.length === 0) return;

    const showNext = () => {
      const idx = indexRef.current % queue.length;
      indexRef.current += 1;
      setCurrent(queue[idx]);
      setVisible(true);
    };

    // Initial show after a short delay
    const initialTimer = setTimeout(showNext, 4000);

    return () => clearTimeout(initialTimer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queue, dismissed]);

  // Auto-cycle every 20-30s with fade transition
  useEffect(() => {
    if (dismissed || queue.length === 0) return;

    const interval = setInterval(() => {
      // Fade out, then swap, then fade in
      setVisible(false);
      setTimeout(() => {
        const idx = indexRef.current % queue.length;
        indexRef.current += 1;
        setCurrent(queue[idx]);
        setVisible(true);
      }, 400);
    }, 25000);

    return () => clearInterval(interval);
  }, [queue, dismissed]);

  if (dismissed || !current) return null;

  return (
    <div
      className={`fixed bottom-4 left-4 z-50 hidden sm:block transition-all duration-400 ease-in-out ${
        visible ? "opacity-100 translate-y-0" : "opacity-0 translate-y-2 pointer-events-none"
      }`}
      role="status"
      aria-live="polite"
    >
      <div className="flex items-start gap-3 rounded-xl bg-zinc-900/95 px-4 py-3 shadow-lg ring-1 ring-zinc-800 backdrop-blur-sm max-w-xs dark:bg-zinc-900/95 dark:ring-zinc-700">
        <span className="text-xl leading-none mt-0.5" aria-hidden="true">
          {current.icon}
        </span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-white leading-snug">
            {current.message}
          </p>
          <p className="mt-0.5 text-xs text-zinc-400">
            {current.timeAgo}
          </p>
        </div>
        <button
          onClick={() => setDismissed(true)}
          aria-label="Dismiss notification"
          className="flex-shrink-0 -mt-0.5 -mr-1 rounded-md p-1 text-zinc-500 transition-colors hover:bg-zinc-800 hover:text-zinc-300"
        >
          <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
    </div>
  );
}
