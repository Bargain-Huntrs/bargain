"use client";

import { useEffect, useState } from "react";

/** the drop countdown — tiktok's hype mechanic, except the hunt is real.
 *  returns null once the drop lands (the parent re-renders buyable state). */
export default function DropCountdown({ dropAt, compact = false, onLanded }: {
  dropAt: string;
  compact?: boolean;
  onLanded?: () => void;
}) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  const ms = new Date(dropAt).getTime() - now;
  if (ms <= 0) {
    onLanded?.();
    return null;
  }

  const s = Math.floor(ms / 1000);
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const soon = ms < 3600000; // final hour — the adrenaline window

  const label = d > 0
    ? `${d}d ${h}h`
    : h > 0
      ? `${h}h ${m}m`
      : `${m}:${String(sec).padStart(2, "0")}`;

  if (compact) {
    return (
      <span className={`inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wide ${soon ? "text-red-300" : "text-amber-300"}`}>
        <span className={`inline-block w-1.5 h-1.5 rounded-full ${soon ? "bg-red-400" : "bg-amber-400"} animate-pulse`} />
        drops in {label}
      </span>
    );
  }

  return (
    <div className={`rounded-xl border ${soon ? "border-red-500/50" : "border-amber-500/40"} bg-[#111] p-4 text-center`}>
      <p className="text-[11px] uppercase tracking-wider text-[#9c9c9c] font-semibold flex items-center justify-center gap-1.5">
        <span className={`inline-block w-2 h-2 rounded-full ${soon ? "bg-red-400" : "bg-amber-400"} animate-pulse`} />
        scheduled drop
      </p>
      <p className={`mt-1 text-3xl font-black tabular-nums tracking-tight ${soon ? "text-red-300" : "text-amber-300"}`}>
        {label}
      </p>
      <p className="text-[11px] text-[#777] mt-1">
        {soon ? "final hour — be here at zero. first come, comps on screen." : "the countdown is the whole point — first come when it lands."}
      </p>
    </div>
  );
}
