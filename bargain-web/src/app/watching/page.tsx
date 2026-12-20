"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { useAuth } from "@/context/AuthContext";
import {
  getWatchedDeals,
  unwatchDeal,
  getPriceAlertSettings,
  setPriceAlertSettings,
  getStoreWatches,
  unwatchStore,
  type StoreWatch,
  type WatchedDeal,
} from "@/lib/api";
import { retailerDisplayName, retailerSlug } from "@/lib/retailers";

function money(n: number | null | undefined): string {
  if (n === null || n === undefined || !Number.isFinite(n)) return "—";
  return `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/**
 * "My Alerts / Watching" — every deal the user watches for price drops,
 * with current prices, unwatch, and the master on/off switch for the
 * emails (this is also the unsubscribe target linked from alert emails).
 */
export default function WatchingPage() {
  const router = useRouter();
  const { user, loading, idToken } = useAuth();

  const [watches, setWatches] = useState<WatchedDeal[]>([]);
  const [storeWatches, setStoreWatches] = useState<StoreWatch[]>([]);
  const [enabled, setEnabled] = useState<boolean>(true);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [toggling, setToggling] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);
  const [removingStore, setRemovingStore] = useState<string | null>(null);

  const loadAll = useCallback(
    async (token: string) => {
      setIsLoading(true);
      setError("");
      try {
        const [rows, stores, settings] = await Promise.all([
          getWatchedDeals(token),
          getStoreWatches(token).catch(() => [] as StoreWatch[]),
          getPriceAlertSettings(token).catch(() => ({ enabled: true })),
        ]);
        setWatches(rows);
        setStoreWatches(stores);
        setEnabled(settings.enabled);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load your watched deals");
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login?next=/watching");
      return;
    }
    if (idToken) {
      queueMicrotask(() => loadAll(idToken));
    }
  }, [user, loading, idToken, router, loadAll]);

  async function handleUnwatch(dealId: string) {
    if (!idToken || removing) return;
    setRemoving(dealId);
    try {
      await unwatchDeal(idToken, dealId);
      setWatches((prev) => prev.filter((w) => w.deal_id !== dealId));
    } catch {
      setError("Could not remove that watch — try again.");
    } finally {
      setRemoving(null);
    }
  }

  async function handleUnwatchStore(retailer: string) {
    if (!idToken || removingStore) return;
    setRemovingStore(retailer);
    try {
      await unwatchStore(idToken, retailer);
      setStoreWatches((prev) => prev.filter((w) => w.retailer !== retailer));
    } catch {
      setError("Could not remove that store alert — try again.");
    } finally {
      setRemovingStore(null);
    }
  }

  async function handleToggleEnabled() {
    if (!idToken || toggling) return;
    const next = !enabled;
    setToggling(true);
    setEnabled(next); // optimistic
    try {
      await setPriceAlertSettings(idToken, next);
    } catch {
      setEnabled(!next); // rollback
      setError("Could not save that setting — try again.");
    } finally {
      setToggling(false);
    }
  }

  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />

      <main className="flex-1 px-6 py-10">
        <div className="mx-auto max-w-3xl">
          <h1 className="text-2xl font-bold text-zinc-900 dark:text-zinc-50">
            Watch alerts
          </h1>
          <p className="mt-2 text-sm text-zinc-500 dark:text-zinc-400">
            Deals and stores you are watching. Price drops and new retailer matches
            share one digest email — at most one per day, never one email per deal.
          </p>

          {/* Master switch — the unsubscribe control linked from alert emails */}
          <div className="mt-6 flex items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-zinc-900">
            <div>
              <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">
                Watch digest emails {enabled ? "on" : "off"}
              </p>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                {enabled
                  ? "You will get one batched email when watched deals drop or watched stores add new deals."
                  : "Alerts paused — your watches stay saved but no emails are sent."}
              </p>
            </div>
            <button
              onClick={handleToggleEnabled}
              disabled={toggling}
              role="switch"
              aria-checked={enabled}
              className={`relative inline-flex h-6 w-11 flex-shrink-0 rounded-full transition-colors disabled:opacity-60 ${
                enabled ? "bg-blue-600" : "bg-zinc-300 dark:bg-zinc-700"
              }`}
            >
              <span
                className={`inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform mt-0.5 ${
                  enabled ? "translate-x-5 ml-0.5" : "translate-x-0.5"
                }`}
              />
            </button>
          </div>

          {error && (
            <p className="mt-4 rounded-lg bg-red-50 px-4 py-2 text-sm text-red-600 dark:bg-red-950 dark:text-red-400">
              {error}
            </p>
          )}

          {isLoading ? (
            <p className="mt-10 text-center text-sm text-zinc-400">Loading your watch alerts…</p>
          ) : watches.length === 0 && storeWatches.length === 0 ? (
            <div className="mt-10 rounded-xl border border-dashed border-zinc-300 p-10 text-center dark:border-zinc-700">
              <p className="text-3xl">🔔</p>
              <p className="mt-3 text-sm font-medium text-zinc-700 dark:text-zinc-300">
                Nothing watched yet
              </p>
              <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                Hit the bell on any deal for price drops, or use a store page alert to watch every new retailer deal.
              </p>
              <Link
                href="/deals"
                className="mt-4 inline-block rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
              >
                Browse deals
              </Link>
            </div>
          ) : (
            <>
              {storeWatches.length > 0 && (
                <section className="mt-8" aria-label="Store alerts">
                  <div className="flex items-baseline justify-between gap-3">
                    <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">
                      Store alerts
                    </h2>
                    <Link href="/stores" className="text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400">
                      Add another store
                    </Link>
                  </div>
                  <ul className="mt-3 space-y-3">
                    {storeWatches.map((w) => {
                      const name = retailerDisplayName(w.retailer);
                      return (
                        <li
                          key={w.retailer}
                          className="flex items-center gap-4 rounded-xl border border-blue-200 bg-blue-50/60 p-4 dark:border-blue-900/60 dark:bg-blue-950/20"
                        >
                          <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-blue-600 text-sm font-extrabold text-white">
                            {name.slice(0, 1).toUpperCase()}
                          </div>
                          <div className="min-w-0 flex-1">
                            <Link
                              href={`/stores/${retailerSlug(w.retailer)}`}
                              className="text-sm font-semibold text-zinc-900 hover:text-blue-600 dark:text-zinc-50"
                            >
                              {name}
                            </Link>
                            <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                              Newly ingested {name} deals are included in your batched digest.
                            </p>
                          </div>
                          <button
                            onClick={() => handleUnwatchStore(w.retailer)}
                            disabled={removingStore === w.retailer}
                            className="flex-shrink-0 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-600 hover:border-red-400 hover:text-red-600 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
                          >
                            {removingStore === w.retailer ? "Removing…" : "Unwatch"}
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              )}

              {watches.length > 0 && (
                <h2 className="mt-8 text-lg font-bold text-zinc-900 dark:text-zinc-50">
                  Deal price watches
                </h2>
              )}
              {watches.length > 0 && (
            <ul className="mt-3 space-y-3">
              {watches.map((w) => {
                const dead = w.deal_status !== "active";
                return (
                  <li
                    key={w.deal_id}
                    className="flex items-center gap-4 rounded-xl border border-zinc-200 p-4 dark:border-zinc-800 dark:bg-zinc-900"
                  >
                    {w.image_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={w.image_url}
                        alt={w.title}
                        className="h-16 w-16 flex-shrink-0 rounded-lg object-cover bg-zinc-100 dark:bg-zinc-800"
                      />
                    ) : (
                      <div className="flex h-16 w-16 flex-shrink-0 items-center justify-center rounded-lg bg-zinc-100 text-2xl dark:bg-zinc-800">
                        🏷️
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      <Link
                        href={`/deals/${w.deal_id}`}
                        className="line-clamp-2 text-sm font-semibold text-zinc-900 hover:text-blue-600 dark:text-zinc-50"
                      >
                        {w.title}
                      </Link>
                      <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                        <span className="text-base font-bold text-zinc-900 dark:text-zinc-50">
                          {money(w.buy_price)}
                        </span>
                        {w.historical_avg != null && w.buy_price != null && w.historical_avg > w.buy_price && (
                          <span className="text-xs text-zinc-400 line-through">
                            {money(w.historical_avg)}
                          </span>
                        )}
                        {w.target_price != null && (
                          <span className="text-xs text-blue-600 dark:text-blue-400">
                            target {money(w.target_price)}
                          </span>
                        )}
                        {dead && (
                          <span className="rounded bg-zinc-200 px-1.5 py-0.5 text-[10px] font-bold uppercase text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
                            deal ended
                          </span>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={() => handleUnwatch(w.deal_id)}
                      disabled={removing === w.deal_id}
                      className="flex-shrink-0 rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-semibold text-zinc-600 hover:border-red-400 hover:text-red-600 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300"
                    >
                      {removing === w.deal_id ? "Removing…" : "Unwatch"}
                    </button>
                  </li>
                );
              })}
            </ul>
              )}
            </>
          )}
        </div>
      </main>

      <Footer />
    </div>
  );
}
