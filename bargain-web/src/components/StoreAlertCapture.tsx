"use client";

import Link from "next/link";
import { useAuth } from "@/context/AuthContext";

function CaptureBell() {
  return (
    <svg
      aria-hidden="true"
      className="h-7 w-7"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 01-3.46 0" />
    </svg>
  );
}

/**
 * Store-page signup capture. Store-wide watch objects are not a backend
 * primitive yet, so the copy is deliberately honest: the free account lets
 * the visitor watch individual live deals from this retailer for price-drop
 * emails. The signup URL carries the retailer context forward.
 */
export default function StoreAlertCapture({
  retailerName,
  storeSlug,
  hasLiveDeals,
}: {
  retailerName: string;
  storeSlug: string;
  hasLiveDeals: boolean;
}) {
  const { isAuthenticated } = useAuth();
  const signupHref =
    `/signup?intent=store-alerts` +
    `&store=${encodeURIComponent(storeSlug)}` +
    `&retailer=${encodeURIComponent(retailerName)}`;
  const signedInHref = hasLiveDeals ? "#store-deals" : "/deals";

  return (
    <section
      aria-label={`Price-drop alerts for ${retailerName} deals`}
      data-capture-band="store-price-alerts"
      className="relative mt-6 overflow-hidden rounded-2xl bg-zinc-950 p-5 text-white shadow-xl ring-1 ring-zinc-800 dark:ring-zinc-700 sm:p-6"
    >
      <div
        aria-hidden="true"
        className="absolute -right-20 -top-24 h-52 w-52 rounded-full bg-blue-500/30 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="absolute -bottom-28 left-1/4 h-48 w-48 rounded-full bg-emerald-400/20 blur-3xl"
      />

      <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex max-w-2xl gap-4">
          <div className="hidden h-12 w-12 flex-shrink-0 items-center justify-center rounded-2xl bg-blue-400/15 text-blue-200 ring-1 ring-blue-300/25 sm:flex">
            <CaptureBell />
          </div>
          <div>
            <span className="rounded-full bg-blue-400/15 px-2.5 py-1 text-[11px] font-extrabold uppercase tracking-[0.16em] text-blue-200 ring-1 ring-blue-300/25">
              Free account alert
            </span>
            <h2 className="mt-3 text-xl font-extrabold tracking-tight sm:text-2xl">
              Price-drop alerts for {retailerName} deals — free
            </h2>
            <p className="mt-2 text-sm leading-6 text-zinc-300">
              {isAuthenticated ? (
                <>
                  Tap Watch on {retailerName} deals you care about and we&apos;ll
                  email you when our tracker detects a lower price. Alerts are
                  account notifications you can manage or turn off anytime.
                </>
              ) : (
                <>
                  Create a free BargainHuntrs account, then tap Watch on{" "}
                  {retailerName} deals you care about. We&apos;ll email you when
                  our tracker detects a lower price. Alerts are account
                  notifications you can manage or turn off anytime.
                </>
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:items-end">
          {isAuthenticated ? (
            <Link
              href={signedInHref}
              className="inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-blue-500 px-5 py-3.5 text-base font-extrabold tracking-tight text-white shadow-lg shadow-blue-950/30 transition-all hover:-translate-y-0.5 hover:bg-blue-400 sm:w-auto sm:min-w-64"
            >
              Choose a deal to watch
            </Link>
          ) : (
            <Link
              href={signupHref}
              className="inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-blue-500 px-5 py-3.5 text-base font-extrabold tracking-tight text-white shadow-lg shadow-blue-950/30 transition-all hover:-translate-y-0.5 hover:bg-blue-400 sm:w-auto sm:min-w-64"
            >
              Create free alert account
            </Link>
          )}
          <p className="mt-3 max-w-64 text-xs leading-5 text-zinc-400 sm:text-right">
            {isAuthenticated
              ? "Open any live deal and use its Watch button for price-drop email alerts."
              : "Account creation is required so we know where to send deal alerts."}
          </p>
        </div>
      </div>
    </section>
  );
}
