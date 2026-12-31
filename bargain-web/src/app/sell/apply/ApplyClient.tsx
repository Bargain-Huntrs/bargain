"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { applyMarketplacePartner, getMarketplacePartnerStatus, MarketplacePartnerStatus, acceptSellerAgreement } from "@/lib/api";

export default function ApplyClient() {
  const [token, setToken] = useState<string | null>(null);
  const [status, setStatus] = useState<MarketplacePartnerStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/sell/apply";
      return;
    }
    setToken(t);
    getMarketplacePartnerStatus(t)
      .then(setStatus)
      .catch(() => setStatus({ status: "not_applied" }))
      .finally(() => setLoading(false));
  }, []);

  async function apply() {
    if (!token) return;
    setBusy(true); setError(null);
    try {
      // clickwrap: applying is the acceptance moment — recorded, versioned,
      // timestamped. the publish gate checks the same row, so the seller
      // never hits a second wall later.
      try { await acceptSellerAgreement(token); } catch { /* acceptance is re-asked at publish if this fails */ }
      await applyMarketplacePartner(token);
      const fresh = await getMarketplacePartnerStatus(token);
      setStatus(fresh);
    } catch (e) {
      setError(e instanceof Error ? e.message : "application failed — try again");
    } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-2xl mx-auto px-4 py-16">
        {loading && <p className="text-center text-[#9c9c9c]">loading…</p>}

        {!loading && status?.status === "approved" && (
          <div className="text-center">
            <p className="text-[11px] uppercase tracking-[0.2em] text-emerald-400 font-semibold mb-3">You&apos;re in</p>
            <h1 className="text-3xl font-bold mb-4">Your shelf is open.</h1>
            <p className="text-[#9c9c9c] mb-2">
              {status.tier === "probation"
                ? `Probation tier: up to ${status.liveCap} live listings. The cap lifts itself at ${status.graduationAt} proven orders — no asking, no waiting on anyone.`
                : `Trusted tier: up to ${status.liveCap} live listings.`}
            </p>
            <p className="text-[#9c9c9c] mb-8">Proven orders so far: {status.provenOrders ?? 0}</p>
            <Link href="/sell/new" className="inline-block bg-emerald-500 hover:bg-emerald-400 text-black font-semibold px-8 py-3 rounded-lg">
              List your first find →
            </Link>
          </div>
        )}

        {!loading && status?.status === "pending" && (
          <div className="text-center">
            <p className="text-[11px] uppercase tracking-[0.2em] text-amber-400 font-semibold mb-3">Application in review</p>
            <h1 className="text-3xl font-bold mb-4">A human is reading it.</h1>
            <p className="text-[#9c9c9c] mb-4">
              The first cohort is hand-picked — that&apos;s not a wall, it&apos;s the quality bar that keeps
              the feed worth browsing. Approvals land fast; this page updates the moment yours does.
            </p>
            <p className="text-sm text-[#666]">Nothing else needed from you right now.</p>
          </div>
        )}

        {!loading && status?.status === "suspended" && (
          <div className="text-center">
            <p className="text-[11px] uppercase tracking-[0.2em] text-red-400 font-semibold mb-3">Account suspended</p>
            <h1 className="text-3xl font-bold mb-4">Here&apos;s exactly what happened.</h1>
            <p className="text-[#9c9c9c] mb-4">
              {status.statusNote || "Contact support for details."}
            </p>
            <p className="text-sm text-[#666]">
              Suspension here always comes with the reason and the path back — never a silent algorithmic kill.
            </p>
          </div>
        )}

        {!loading && (!status || status.status === "not_applied") && (
          <div>
            <p className="text-[11px] uppercase tracking-[0.2em] text-emerald-400 font-semibold mb-3 text-center">Partner application</p>
            <h1 className="text-3xl font-bold mb-6 text-center">One click. A human says yes.</h1>

            <div className="bg-[#111] border border-[#222] rounded-xl p-6 mb-6 space-y-4 text-[15px] text-[#c9c9c9]">
              <p>
                <strong className="text-white">How this works:</strong> the first seller cohort is hand-picked
                from the reseller community. Applying is a signal, not a form marathon — your account is the application.
              </p>
              <p>
                <strong className="text-white">What you start with:</strong> a probation shelf of 5 live listings.
                Prove yourself on the small shelf and the caps relax themselves — at 15 proven orders
                you graduate automatically. No asking. No waiting on anyone&apos;s mood.
              </p>
              <p>
                <strong className="text-white">What we expect:</strong> real photos of the real item, honest
                condition, shipped inside 2 days. The comps engine prices against real sold data — trust is
                the whole product, and it cuts both ways.
              </p>
              <p>
                <strong className="text-white">What you keep:</strong> 90% of every sale. That&apos;s the whole fee.
              </p>
            </div>

            {error && <p className="text-red-400 text-sm mb-4 text-center">{error}</p>}

            <div className="text-center">
              <button
                onClick={apply}
                disabled={busy}
                className="bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-black font-semibold px-10 py-3 rounded-lg"
              >
                {busy ? "applying…" : "Apply to sell"}
              </button>
              <p className="text-xs text-[#666] mt-4">One click — no essays, no forms. Reviewed by a person.</p>
              <p className="text-xs text-[#666] mt-2">
                By applying you agree to the{" "}
                <Link href="/sell/agreement" className="text-emerald-400 underline underline-offset-2">Partner Seller Agreement</Link>.
              </p>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
