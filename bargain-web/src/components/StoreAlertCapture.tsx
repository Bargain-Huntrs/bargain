"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { getWatchedStoreIds, unwatchStore, watchStore } from "@/lib/api";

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

function comparableRetailer(value: string): string {
  return value
    .toLowerCase()
    .replace(/[']/g, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

/**
 * Store-level watch capture. Signed-in visitors create a real retailer watch;
 * guests carry the store context through signup, where the watch is created
 * automatically after registration.
 */
export default function StoreAlertCapture({
  retailerName,
  retailerKey,
  storeSlug,
  hasLiveDeals,
}: {
  retailerName: string;
  retailerKey: string;
  storeSlug: string;
  hasLiveDeals: boolean;
}) {
  const { isAuthenticated, idToken } = useAuth();
  const [watching, setWatching] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const watchKey = comparableRetailer(retailerKey || storeSlug);

  const signupHref =
    `/signup?intent=store-alerts` +
    `&store=${encodeURIComponent(storeSlug)}` +
    `&retailer=${encodeURIComponent(retailerName)}` +
    `&retailerKey=${encodeURIComponent(retailerKey || storeSlug)}` +
    `&next=${encodeURIComponent(`/stores/${storeSlug}`)}`;

  useEffect(() => {
    if (!idToken) return;
    let cancelled = false;
    getWatchedStoreIds(idToken)
      .then((ids) => {
        if (cancelled) return;
        const normalized = ids.map(comparableRetailer);
        setWatching(normalized.includes(watchKey));
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [idToken, watchKey]);

  const toggleWatch = useCallback(async () => {
    if (!idToken || busy) return;
    setBusy(true);
    setError("");
    const wasWatching = watching;
    setWatching(!wasWatching);
    try {
      if (wasWatching) {
        await unwatchStore(idToken, retailerKey || storeSlug);
      } else {
        await watchStore(idToken, retailerKey || storeSlug);
      }
    } catch {
      setWatching(wasWatching);
      setError("Could not update that store alert — try again.");
    } finally {
      setBusy(false);
    }
  }, [busy, idToken, watching, retailerKey, storeSlug]);

  return (
    <section
      aria-label={`New-deal alerts for ${retailerName}`}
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
              Free store alert
            </span>
            <h2 className="mt-3 text-xl font-extrabold tracking-tight sm:text-2xl">
              New {retailerName} deals by email — free
            </h2>
            <p className="mt-2 text-sm leading-6 text-zinc-300">
              {isAuthenticated ? (
                <>
                  Watch {retailerName} and we&apos;ll email you when our scanners
                  ingest new deals from this retailer. Matches are batched into
                  a digest — never one email per deal.
                </>
              ) : (
                <>
                  Create a free BargainHuntrs account and we&apos;ll start watching{" "}
                  {retailerName} for you automatically. New matches are batched
                  into a digest — never one email per deal.
                </>
              )}
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:items-end">
          {isAuthenticated ? (
            <>
              <button
                type="button"
                onClick={toggleWatch}
                disabled={busy}
                className={`inline-flex min-h-12 w-full items-center justify-center rounded-xl px-5 py-3.5 text-base font-extrabold tracking-tight shadow-lg transition-all disabled:opacity-60 sm:w-auto sm:min-w-64 ${
                  watching
                    ? "bg-white text-blue-700 shadow-blue-950/20 hover:bg-blue-50"
                    : "bg-blue-500 text-white shadow-blue-950/30 hover:-translate-y-0.5 hover:bg-blue-400"
                }`}
              >
                {busy
                  ? "Saving…"
                  : watching
                    ? `Watching ${retailerName} — alerts on`
                    : `Watch new ${retailerName} deals`}
              </button>
              <Link
                href="/watching"
                className="mt-3 text-xs font-semibold text-blue-200 underline underline-offset-4 hover:text-white"
              >
                Manage your alerts
              </Link>
            </>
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
              ? watching
                ? "New retailer matches join your existing watch digest. Turn this off anytime."
                : hasLiveDeals
                  ? "One click watches this retailer; individual deal price-drop bells stay available below."
                  : "One click watches this retailer even while the shelf is empty."
              : "Account creation is required so we know where to send deal alerts."}
          </p>
          {error && <p className="mt-2 text-xs font-medium text-red-300">{error}</p>}
        </div>
      </div>
    </section>
  );
}
