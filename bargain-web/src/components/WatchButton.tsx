"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { getWatchedDealIds, watchDeal, unwatchDeal } from "@/lib/api";

function BellIcon({ filled }: { filled: boolean }) {
  return (
    <svg
      className="h-4 w-4"
      viewBox="0 0 24 24"
      fill={filled ? "currentColor" : "none"}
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
 * Watch/unwatch a deal for price-drop emails.
 *
 * variant="icon" — compact overlay button for deal cards (matches the
 * save/clip button styling). variant="full" — labeled button for the deal
 * detail page. Guests are sent to signup; state syncs optimistically and
 * rolls back on failure.
 */
export default function WatchButton({
  dealId,
  variant = "icon",
  initialWatching = null,
  className = "",
}: {
  dealId: string;
  variant?: "icon" | "full" | "hero";
  initialWatching?: boolean | null;
  className?: string;
}) {
  const { idToken } = useAuth();
  const router = useRouter();
  const [watching, setWatching] = useState<boolean>(initialWatching ?? false);
  const [busy, setBusy] = useState(false);

  // Parent-supplied state (e.g. a page-level ids fetch) is authoritative —
  // sync when it arrives/changes.
  useEffect(() => {
    if (initialWatching === null) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) setWatching(initialWatching);
    });
    return () => {
      cancelled = true;
    };
  }, [initialWatching]);

  // If the parent doesn't know the initial state, resolve it once authed.
  useEffect(() => {
    if (!idToken || initialWatching !== null) return;
    let cancelled = false;
    getWatchedDealIds(idToken)
      .then((ids) => {
        if (!cancelled) setWatching(ids.includes(dealId));
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [idToken, dealId, initialWatching]);

  const toggle = useCallback(
    async (e: React.MouseEvent) => {
      e.preventDefault();
      e.stopPropagation();
      if (busy) return;
      if (!idToken) {
        router.push(`/signup?intent=price-drop&watchDeal=${encodeURIComponent(dealId)}`);
        return;
      }
      setBusy(true);
      const was = watching;
      setWatching(!was);
      try {
        if (was) await unwatchDeal(idToken, dealId);
        else await watchDeal(idToken, dealId);
      } catch {
        setWatching(was); // rollback
      } finally {
        setBusy(false);
      }
    },
    [busy, idToken, watching, dealId, router]
  );

  if (variant === "hero") {
    return (
      <button
        onClick={toggle}
        disabled={busy}
        title={
          watching
            ? "Watching — click to stop price-drop alerts for this deal"
            : "Watch this deal — get an email when the price drops"
        }
        className={`inline-flex min-h-12 w-full items-center justify-center gap-2.5 rounded-xl px-5 py-3.5 text-base font-extrabold tracking-tight shadow-lg transition-all disabled:opacity-60 sm:w-auto sm:min-w-56 ${
          watching
            ? "bg-white text-blue-700 shadow-blue-950/20 hover:bg-blue-50"
            : "bg-blue-500 text-white shadow-blue-950/30 hover:-translate-y-0.5 hover:bg-blue-400"
        } ${className}`}
      >
        <BellIcon filled={watching} />
        {watching ? "Watching — alerts on" : "Watch for price drops"}
      </button>
    );
  }

  if (variant === "full") {
    return (
      <button
        onClick={toggle}
        disabled={busy}
        title={
          watching
            ? "Watching — click to stop price-drop alerts for this deal"
            : "Watch this deal — get an email when the price drops"
        }
        className={`inline-flex w-fit items-center gap-2 rounded-lg border px-4 py-2.5 text-sm font-semibold transition-colors disabled:opacity-60 ${
          watching
            ? "border-blue-600 bg-blue-50 text-blue-700 hover:bg-blue-100 dark:border-blue-500 dark:bg-blue-950 dark:text-blue-300"
            : "border-zinc-300 bg-white text-zinc-700 hover:border-blue-500 hover:text-blue-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
        } ${className}`}
      >
        <BellIcon filled={watching} />
        {watching ? "Watching — price-drop alerts on" : "Watch for price drops"}
      </button>
    );
  }

  return (
    <button
      onClick={toggle}
      disabled={busy}
      title={
        watching
          ? "Watching — click to stop price-drop alerts"
          : "Watch — get an email when the price drops"
      }
      className={`rounded-full p-1.5 shadow-sm transition-colors disabled:opacity-60 ${
        watching
          ? "bg-blue-600 text-white"
          : "bg-white/90 text-zinc-500 hover:text-blue-600 dark:bg-zinc-800/90"
      } ${className}`}
    >
      <BellIcon filled={watching} />
    </button>
  );
}
