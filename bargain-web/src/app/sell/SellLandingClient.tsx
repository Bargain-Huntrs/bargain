"use client";

import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { useEffect, useState } from "react";

// the honest math table — factual fee comparison, no invented promises
const COMPARISON = [
  { platform: "eBay", cut: "~13.6% + listing fees", note: "plus promoted-listing traps" },
  { platform: "Poshmark", cut: "20%", note: "flat cut on most sales" },
  { platform: "Mercari", cut: "10%", note: "same rate — plus buyer-side fees & weight-adjustment disputes" },
  { platform: "Amazon", cut: "~15% + ads", note: "and they compete against you" },
  { platform: "BargainHuntrs", cut: "10% flat", note: "everything included. that's the whole fee.", highlight: true },
];

export default function SellLandingClient() {
  const [authed, setAuthed] = useState(false);
  useEffect(() => {
    setAuthed(!!authService.getToken?.() || !!localStorage.getItem("bargain_auth_token"));
  }, []);

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main>
        {/* hero — the inversion in three lines */}
        <section className="max-w-4xl mx-auto px-4 pt-16 pb-12 text-center">
          <p className="text-[11px] uppercase tracking-[0.2em] text-emerald-400 font-semibold">For hunters, flippers & resellers</p>
          <h1 className="mt-4 text-4xl md:text-6xl font-bold tracking-tight leading-[1.05]">
            You hunt.<br />We sell.<br /><span className="text-emerald-400">You keep 90%.</span>
          </h1>
          <p className="mt-6 text-lg text-[#9c9c9c] max-w-2xl mx-auto leading-relaxed">
            No store to build, no rent, no listing fees, no ad auctions. Snap 4 photos —
            our engine writes the listing, prices it against real sold comps, and the feed
            brings the buyers. You ship it. That&apos;s the whole job.
          </p>
          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link href={authed ? "/sell/new" : "/login?next=/sell/new"}
              className="rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-8 py-4 text-lg transition-colors">
              List your first find — free
            </Link>
            <Link href="/marketplace" className="text-sm text-[#9c9c9c] hover:text-emerald-400">see the marketplace →</Link>
          </div>
        </section>

        {/* the math table — radical transparency as a weapon */}
        <section className="max-w-3xl mx-auto px-4 py-12">
          <h2 className="text-xl font-bold text-center">What you actually keep, per platform</h2>
          <div className="mt-6 rounded-2xl border border-[#232323] overflow-hidden">
            {COMPARISON.map((row) => (
              <div key={row.platform}
                className={`flex items-center justify-between px-5 py-4 border-b border-[#1d1d1d] last:border-0 ${row.highlight ? "bg-emerald-500/10" : "bg-[#111]"}`}>
                <div>
                  <p className={`font-semibold ${row.highlight ? "text-emerald-400" : ""}`}>{row.platform}</p>
                  <p className="text-xs text-[#777]">{row.note}</p>
                </div>
                <p className={`text-sm font-mono ${row.highlight ? "text-emerald-400 font-bold" : "text-[#9c9c9c]"}`}>{row.cut}</p>
              </div>
            ))}
          </div>
          <p className="text-center text-xs text-[#666] mt-3">Fee structures as publicly documented by each platform. Ours is one number.</p>
        </section>

        {/* the machine — what sellers never have to do */}
        <section className="max-w-4xl mx-auto px-4 py-12">
          <h2 className="text-xl font-bold text-center mb-8">The machine does the parts you hate</h2>
          <div className="grid md:grid-cols-3 gap-4">
            {[
              ["4 photos, 60 seconds", "Snap your find. The listing writes itself — title, description, category. You never open a form builder."],
              ["Priced with data, not panic", "Real sold comps at the moment you list. You'll never underprice a grail or overprice into a graveyard again."],
              ["Buyers come to you", "The feed distributes demand — you never run ads, never SEO, never beg an algorithm. Selling is our job."],
              ["30-day returns, handled", "The returns engine runs itself — our commitment is refunds in hours, and most never need anything shipped anywhere."],
              ["A human answers", "Not a ticket queue. Not an AI loop. When something breaks, a person is on it — and you can reply to any email we send."],
              ["Fix-before-strike", "Policy issue? You get told, with time to fix it. Nobody wakes up banned. That's the Amazon sin we never commit."],
            ].map(([t, s]) => (
              <div key={t} className="rounded-2xl border border-[#232323] bg-[#111] p-5">
                <p className="font-semibold text-[15px]">{t}</p>
                <p className="text-sm text-[#9c9c9c] mt-2 leading-relaxed">{s}</p>
              </div>
            ))}
          </div>
        </section>

        {/* how it works */}
        <section className="max-w-3xl mx-auto px-4 py-12">
          <h2 className="text-xl font-bold text-center mb-8">How it actually works</h2>
          <ol className="space-y-4">
            {[
              ["Snap 4 photos", "Real photos of your real item. One-of-one means exactly that — scarcity is the point."],
              ["The oracle prices it", "Comps from actually-sold listings. Take the suggestion or set your own — the data is yours either way."],
              ["It sells in the feed", "Buyers find it scrolling, not searching. You get an email when it sells."],
              ["You ship within 2 days", "Any carrier with tracking. Dispatch deadline enforced — reliability is the whole platform."],
              ["You get paid", "Delivery confirmed, payout releases to your bank. Your cut: 90%. The math is on this page because we mean it."],
            ].map(([t, s], i) => (
              <li key={t} className="flex gap-4 rounded-2xl border border-[#232323] bg-[#111] p-5">
                <span className="text-emerald-400 font-bold text-xl shrink-0">{i + 1}</span>
                <div>
                  <p className="font-semibold">{t}</p>
                  <p className="text-sm text-[#9c9c9c] mt-1">{s}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="text-center mt-10">
            <Link href={authed ? "/sell/new" : "/login?next=/sell/new"}
              className="inline-block rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-8 py-4 text-lg transition-colors">
              Start — it&apos;s free to list
            </Link>
            <p className="text-xs text-[#666] mt-3">Founding sellers are being hand-onboarded now. Early hunters get the white-glove treatment.</p>
          </div>
        </section>
      </main>
      <Footer />
    </div>
  );
}
