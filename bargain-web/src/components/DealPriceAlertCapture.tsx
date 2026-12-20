"use client";

import WatchButton from "@/components/WatchButton";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";

/**
 * Co-equal next-step band for deal detail pages: the retention action
 * (watching for a price drop) is presented with the same visual weight as
 * the monetized offsite click instead of sitting underneath it as a small
 * bordered button.
 */
export default function DealPriceAlertCapture({
  dealId,
  retailer,
  clickUrl,
}: {
  dealId: string;
  retailer: string;
  clickUrl: string | null;
}) {
  return (
    <section
      aria-label="Deal actions"
      data-capture-band="deal-price-alerts"
      className={`mt-6 grid gap-3 ${clickUrl ? "lg:grid-cols-2" : "grid-cols-1"}`}
    >
      <div className="relative overflow-hidden rounded-2xl bg-zinc-950 p-5 text-white shadow-xl ring-1 ring-zinc-800 dark:ring-zinc-700">
        <div
          aria-hidden="true"
          className="absolute -right-16 -top-20 h-44 w-44 rounded-full bg-blue-500/30 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="absolute -bottom-24 left-1/3 h-40 w-40 rounded-full bg-emerald-400/20 blur-3xl"
        />
        <div className="relative flex h-full flex-col">
          <span className="w-fit rounded-full bg-blue-400/15 px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-[0.16em] text-blue-200 ring-1 ring-blue-300/25">
            Free account alert
          </span>
          <h2 className="mt-3 text-xl font-extrabold tracking-tight sm:text-2xl">
            Price-drop alerts for this deal — free
          </h2>
          <p className="mt-2 text-sm leading-6 text-zinc-300">
            Watch this {retailer} deal and we&apos;ll email you when our price
            tracker detects a lower price. Alerts are account notifications you
            can manage or turn off anytime.
          </p>
          <div className="mt-5">
            <WatchButton dealId={dealId} variant="hero" />
          </div>
          <p className="mt-3 text-xs leading-5 text-zinc-400">
            Guests create a free account first so we know where to send the
            alert, then the watch is added.
          </p>
        </div>
      </div>

      {clickUrl && (
        <div className="flex h-full flex-col rounded-2xl border border-emerald-200 bg-emerald-50 p-5 shadow-sm dark:border-emerald-900/60 dark:bg-emerald-950/30">
          <span className="w-fit rounded-full bg-emerald-600/10 px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-[0.16em] text-emerald-700 ring-1 ring-emerald-600/20 dark:text-emerald-300">
            Live merchant price
          </span>
          <h2 className="mt-3 text-xl font-extrabold tracking-tight text-zinc-950 dark:text-zinc-50 sm:text-2xl">
            Ready to buy at {retailer}?
          </h2>
          <p className="mt-2 flex-1 text-sm leading-6 text-zinc-700 dark:text-zinc-300">
            Check the merchant&apos;s live price and availability before buying.
            Retailer prices can change or expire without notice.
          </p>
          <div className="mt-5">
            <a
              href={clickUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-emerald-600 px-5 py-3.5 text-base font-extrabold tracking-tight text-white shadow-lg shadow-emerald-600/20 transition-all hover:-translate-y-0.5 hover:bg-emerald-500 sm:w-auto sm:min-w-56"
            >
              View Deal →
            </a>
          </div>
          <AffiliateDisclosure className="mt-3" />
        </div>
      )}
    </section>
  );
}
