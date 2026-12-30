"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { getPayoutStatus, onboardPayouts } from "@/lib/api";

export default function PayoutsReturnClient() {
  const [status, setStatus] = useState<{ onboarded: boolean; payoutsEnabled: boolean; throttled: boolean; provenOrders: number } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/sell/payouts";
      return;
    }
    getPayoutStatus(t).then(setStatus).catch(() => {});
  }, []);

  async function resume() {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) return;
    setBusy(true);
    try {
      const { onboardingUrl } = await onboardPayouts(t);
      window.location.href = onboardingUrl;
    } catch {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-lg mx-auto px-4 py-16 text-center">
        {!status && <div className="h-24 rounded-2xl bg-[#141414] animate-pulse" />}
        {status && (
          <>
            {status.payoutsEnabled ? (
              <>
                <h1 className="text-2xl font-bold text-emerald-400">Payouts are live</h1>
                <p className="text-sm text-[#9c9c9c] mt-3">
                  Your bank is connected. When a delivery confirms, your share releases automatically.
                  {status.throttled && ` Track record building: ${status.provenOrders}/10 proven orders.`}
                </p>
              </>
            ) : (
              <>
                <h1 className="text-2xl font-bold text-amber-400">Almost there</h1>
                <p className="text-sm text-[#9c9c9c] mt-3">
                  Stripe needs a few more details before money can flow. Takes about 3 minutes.
                </p>
                <button onClick={resume} disabled={busy}
                  className="mt-6 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-8 py-3.5 disabled:opacity-50">
                  {busy ? "opening…" : "finish setup"}
                </button>
              </>
            )}
            <Link href="/sell/listings" className="block mt-8 text-sm text-emerald-400 hover:text-emerald-300">
              back to your dashboard →
            </Link>
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}
