"use client";

import Link from "next/link";
import { authService } from "@/lib/authService";
import { useEffect, useState } from "react";

/* sellers page — same framework as the homepage feed: pure black, zinc
 * borders, emerald accent, plain-english lowercase voice. no legacy header,
 * no corporate footer, no marketing-section boxes. owner directive 2027-01-01.
 * the content (fee math, the machine, the steps) is unchanged — it's honest
 * and it converts. only the frame was wrong. */

const COMPARISON = [
  { platform: "eBay", cut: "~13.6% + listing fees", note: "plus promoted-listing traps" },
  { platform: "Poshmark", cut: "20%", note: "flat cut on most sales" },
  { platform: "Mercari", cut: "10%", note: "same rate — plus buyer-side fees & weight disputes" },
  { platform: "Amazon", cut: "~15% + ads", note: "and they compete against you" },
  { platform: "BargainHuntrs", cut: "10% flat", note: "everything included. that's the whole fee.", highlight: true },
];

export default function SellLandingClient() {
  const [authed, setAuthed] = useState(false);
  useEffect(() => {
    setAuthed(!!authService.getToken?.() || !!localStorage.getItem("bargain_auth_token"));
  }, []);

  const cta = authed ? "/sell/new" : "/login?next=/sell/new";

  return (
    <div className="dark min-h-screen bg-black text-white">
      {/* minimal top bar — same chrome as the feed, not the corporate header */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-zinc-800/80 bg-black/90 px-4 py-3 backdrop-blur">
        <Link href="/" className="flex items-center">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/logos/wordmark-dark%404x.png" alt="BargainHuntrs" width={287} height={71}
            className="h-8 w-auto drop-shadow-[0_0_12px_rgba(16,185,129,0.45)]" />
        </Link>
        <nav className="flex items-center gap-4 text-xs font-bold uppercase tracking-wider">
          <Link href="/deals" className="text-white/70 hover:text-white transition-colors">shop now</Link>
          <Link href="/login" className="text-white/70 hover:text-white transition-colors">sign in</Link>
        </nav>
      </header>

      <main className="mx-auto max-w-2xl px-4 pb-24">
        {/* hero — the inversion, big black-weight type like the feed cards */}
        <section className="pt-14 pb-10 text-center">
          <p className="text-[11px] uppercase tracking-[0.25em] text-emerald-400/80 font-bold">for hunters, flippers &amp; resellers</p>
          <h1 className="mt-5 text-5xl font-black tracking-tighter leading-[1.02]">
            you hunt.<br />we sell.<br />
            <span className="text-emerald-400 drop-shadow-[0_0_24px_rgba(16,185,129,0.45)]">you keep 90%.</span>
          </h1>
          <p className="mt-6 text-base text-zinc-400 leading-relaxed max-w-lg mx-auto">
            no store to build, no rent, no listing fees, no ad auctions. snap 4 photos —
            the engine writes the listing, prices it against real sold comps, and the feed
            brings the buyers. you ship it. that&apos;s the whole job.
          </p>
          <div className="mt-8 flex flex-col items-center gap-3">
            <Link href={cta}
              className="rounded-full bg-emerald-500 px-8 py-4 text-lg font-black text-black shadow-[0_0_30px_rgba(16,185,129,0.5)] transition-colors hover:bg-emerald-400">
              list your first find — free
            </Link>
            <Link href="/marketplace" className="text-xs font-bold uppercase tracking-wider text-zinc-500 hover:text-emerald-300">
              see the marketplace →
            </Link>
          </div>
        </section>

        {/* the math table — radical transparency as a weapon */}
        <section className="py-8">
          <h2 className="text-center text-xs font-bold uppercase tracking-[0.25em] text-zinc-500">what you actually keep, per platform</h2>
          <div className="mt-5 overflow-hidden rounded-2xl border border-zinc-800">
            {COMPARISON.map((row) => (
              <div key={row.platform}
                className={`flex items-center justify-between border-b border-zinc-800/70 px-5 py-4 last:border-0 ${row.highlight ? "bg-emerald-500/10" : "bg-zinc-950"}`}>
                <div>
                  <p className={`font-bold ${row.highlight ? "text-emerald-400" : "text-zinc-200"}`}>{row.platform}</p>
                  <p className="text-xs text-zinc-500">{row.note}</p>
                </div>
                <p className={`font-mono text-sm ${row.highlight ? "font-black text-emerald-400" : "text-zinc-400"}`}>{row.cut}</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-center text-[11px] text-zinc-600">fee structures as publicly documented by each platform. ours is one number.</p>
        </section>

        {/* the machine — what sellers never have to do */}
        <section className="py-8">
          <h2 className="text-center text-xs font-bold uppercase tracking-[0.25em] text-zinc-500">the machine does the parts you hate</h2>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {[
              ["4 photos, 60 seconds", "snap your find. the listing writes itself — title, description, category. you never open a form builder."],
              ["priced with data, not panic", "real sold comps at the moment you list. never underprice a grail or overprice into a graveyard again."],
              ["buyers come to you", "the feed distributes demand — you never run ads, never SEO, never beg an algorithm. selling is our job."],
              ["30-day returns, handled", "the returns engine runs itself — refunds in hours, and most never need anything shipped anywhere."],
              ["a human answers", "not a ticket queue. not an AI loop. when something breaks, a person is on it."],
              ["fix-before-strike", "policy issue? you get told, with time to fix it. nobody wakes up banned."],
            ].map(([t, s]) => (
              <div key={t} className="rounded-2xl border border-zinc-800 bg-zinc-950 p-5">
                <p className="font-bold text-[15px] text-zinc-100">{t}</p>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">{s}</p>
              </div>
            ))}
          </div>
        </section>

        {/* how it works — the steps, feed-card numbered */}
        <section className="py-8">
          <h2 className="text-center text-xs font-bold uppercase tracking-[0.25em] text-zinc-500">how it actually works</h2>
          <ol className="mt-5 space-y-3">
            {[
              ["snap 4 photos", "real photos of your real item. one-of-one means exactly that — scarcity is the point."],
              ["the oracle prices it", "comps from actually-sold listings. take the suggestion or set your own — the data is yours either way."],
              ["it sells in the feed", "buyers find it scrolling, not searching. you get an email when it sells."],
              ["you ship within 2 days", "any carrier with tracking. reliability is the whole platform."],
              ["you get paid", "delivery confirmed, payout releases to your bank. your cut: 90%."],
            ].map(([t, s], i) => (
              <li key={t} className="flex gap-4 rounded-2xl border border-zinc-800 bg-zinc-950 p-5">
                <span className="shrink-0 text-2xl font-black text-emerald-400">{i + 1}</span>
                <div>
                  <p className="font-bold text-zinc-100">{t}</p>
                  <p className="mt-1 text-sm text-zinc-400">{s}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="mt-10 text-center">
            <Link href={cta}
              className="inline-block rounded-full bg-emerald-500 px-8 py-4 text-lg font-black text-black shadow-[0_0_30px_rgba(16,185,129,0.5)] transition-colors hover:bg-emerald-400">
              start — it&apos;s free to list
            </Link>
            <p className="mt-3 text-[11px] text-zinc-600">founding sellers are being hand-onboarded now.</p>
          </div>
        </section>
      </main>
    </div>
  );
}
