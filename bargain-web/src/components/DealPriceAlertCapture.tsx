"use client";

import WatchButton from "@/components/WatchButton";
import AffiliateDisclosure from "@/components/AffiliateDisclosure";

/**
 * Co-equal next-step band for deal detail pages: the retention action
 * (watching for a price drop) is presented with the same visual weight as
 * the monetized offsite click instead of sitting underneath it as a small
 * bordered button. The actions share one compact dark band so both remain
 * visible high in the product column instead of wrapping into narrow cards.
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
      className="relative mt-6 overflow-hidden rounded-2xl bg-zinc-950 p-5 text-white shadow-xl ring-1 ring-zinc-800 dark:ring-zinc-700"
    >
      <div
        aria-hidden="true"
        className="absolute -right-16 -top-20 h-44 w-44 rounded-full bg-blue-500/30 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="absolute -bottom-24 left-1/3 h-40 w-40 rounded-full bg-emerald-400/20 blur-3xl"
      />

      <div className="relative">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-blue-400/15 px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-[0.16em] text-blue-200 ring-1 ring-blue-300/25">
            Free account alert
          </span>
          {clickUrl && (
            <span className="rounded-full bg-emerald-400/10 px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-[0.16em] text-emerald-200 ring-1 ring-emerald-300/20">
              Live merchant price
            </span>
          )}
        </div>

        <h2 className="mt-3 text-xl font-extrabold tracking-tight sm:text-2xl">
          Price-drop alerts for this deal — free
        </h2>
        <p className="mt-2 max-w-xl text-sm leading-6 text-zinc-300">
          Watch this {retailer} deal and we&apos;ll email you when our price
          tracker detects a lower price. Alerts are account notifications you
          can manage or turn off anytime.
        </p>

        <div className={`mt-5 grid gap-3 ${clickUrl ? "sm:grid-cols-[1.08fr_0.92fr]" : ""}`}>
          <div>
            <p className="mb-2 text-[11px] font-extrabold uppercase tracking-[0.14em] text-blue-200">
              Keep tracking it
            </p>
            <WatchButton dealId={dealId} variant="hero" />
          </div>

          {clickUrl && (
            <div>
              <p className="mb-2 text-[11px] font-extrabold uppercase tracking-[0.14em] text-emerald-200">
                Ready to buy?
              </p>
              <a
                href={clickUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-emerald-500 px-5 py-3.5 text-base font-extrabold tracking-tight text-white shadow-lg shadow-emerald-950/30 transition-all hover:-translate-y-0.5 hover:bg-emerald-400"
              >
                View Deal →
              </a>
            </div>
          )}
        </div>

        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
          <p className="text-xs leading-5 text-zinc-400">
            Guests create a free account first so we know where to send the
            alert, then the watch is added.
          </p>
          {clickUrl && <AffiliateDisclosure className="sm:max-w-56 sm:text-right" />}
        </div>
      </div>
    </section>
  );
}
