"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import {
  getMarketplaceOrder, confirmMarketplaceDelivery, requestMarketplaceReturn, uploadReturnEvidence, rateSeller, payForOrder,
  type MarketplaceOrder,
} from "@/lib/api";
import { authService } from "@/lib/authService";

const RETURN_REASONS: { code: string; label: string; sellerFault: boolean }[] = [
  { code: "not_as_described", label: "Not as described", sellerFault: true },
  { code: "damaged", label: "Arrived damaged", sellerFault: true },
  { code: "wrong_item", label: "Wrong item sent", sellerFault: true },
  { code: "defective", label: "Defective / doesn't work", sellerFault: true },
  { code: "changed_mind", label: "Changed my mind", sellerFault: false },
  { code: "other", label: "Something else", sellerFault: false },
];

const STATUS_LABEL: Record<string, string> = {
  created: "Awaiting payment",
  paid: "Paid — seller is packing it",
  dispatched: "On its way",
  delivered: "Delivered",
  payout_released: "Delivered",
  cancelled: "Cancelled",
  refunded: "Refunded",
  returned: "Returned",
};

export default function OrderPageClient({ id }: { id: string }) {
  const [order, setOrder] = useState<MarketplaceOrder | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [returnState, setReturnState] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [returnOpen, setReturnOpen] = useState(false);
  const [reasonCode, setReasonCode] = useState<string>("");
  const [reasonText, setReasonText] = useState("");
  const [evidence, setEvidence] = useState<string[]>([]);
  const [stars, setStars] = useState(0);
  const [ratingBody, setRatingBody] = useState("");
  const [rated, setRated] = useState(false);
  const [uploading, setUploading] = useState(false);

  function load() {
    getMarketplaceOrder(id).then(setOrder).catch((e) => setError(e.message));
  }
  useEffect(load, [id]);

  const [paying, setPaying] = useState(false);
  async function payNow() {
    setPaying(true);
    try {
      const { checkoutUrl } = await payForOrder(id);
      window.location.href = checkoutUrl;
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "payment failed");
      setPaying(false);
    }
  }

  async function confirmDelivery() {
    setWorking(true);
    try {
      await confirmMarketplaceDelivery(id);
      setNotice("Delivery confirmed — thank you. The seller's payout is being released.");
      load();
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "failed");
    } finally {
      setWorking(false);
    }
  }

  async function attachEvidence(file: File) {
    const token = authService.getToken();
    if (!token) { setNotice("Log in to attach photos — or submit without them and we'll follow up by email."); return; }
    setUploading(true);
    try {
      const r = await uploadReturnEvidence(token, file);
      setEvidence((ev) => [...ev, r.url].slice(0, 6));
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function submitRating() {
    const token = authService.getToken();
    if (!token) { setNotice("Log in with the email you ordered with to rate this seller."); return; }
    if (!stars) { setNotice("Tap the stars first."); return; }
    setWorking(true);
    try {
      await rateSeller(token, id, stars, ratingBody);
      setRated(true);
      setNotice("Thanks — your rating shapes this seller's standing.");
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "rating failed");
    } finally {
      setWorking(false);
    }
  }

  async function startReturn() {
    if (!returnOpen) { setReturnOpen(true); return; }
    if (!reasonCode) { setNotice("Pick the reason that fits best — it decides who covers shipping."); return; }
    setWorking(true);
    try {
      const r = await requestMarketplaceReturn(id, reasonText || undefined, reasonCode, evidence.length ? evidence : undefined);
      setReturnState(r.status);
      setReturnOpen(false);
      setNotice(r.message);
      load();
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "failed");
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-2xl mx-auto px-4 py-12">
        {error && <p className="text-red-400">{error}</p>}
        {!order && !error && <div className="h-40 rounded-2xl bg-[#141414] animate-pulse" />}
        {order && (
          <>
            <div className="rounded-2xl border border-[#232323] bg-[#111] p-6">
              <p className="text-[11px] uppercase tracking-wider text-[#777]">Order {order.id.slice(0, 8)}</p>
              <h1 className="text-xl font-bold mt-1">{order.itemTitle || "Marketplace order"}</h1>
              <p className="mt-3 text-2xl font-bold">${order.totalPrice.toFixed(2)}</p>
              <p className="text-xs text-[#888] mt-0.5">includes ${order.shippingPrice.toFixed(2)} shipping</p>

              <div className="mt-5 rounded-xl bg-[#0d0d0d] border border-[#222] px-4 py-3">
                <p className="text-sm font-semibold text-emerald-400">{STATUS_LABEL[order.status] || order.status}</p>
                {order.status === "created" && (
                  <div className="mt-3">
                    <p className="text-xs text-amber-300/90 mb-2">you won the auction — payment completes the hunt. the window is 48 hours, then the find goes back in the water.</p>
                    <button onClick={payNow} disabled={paying}
                      className="w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3 text-sm transition-colors disabled:opacity-50">
                      {paying ? "opening secure checkout…" : `pay $${order.totalPrice.toFixed(2)} now`}
                    </button>
                  </div>
                )}
                {order.trackingNumber && (
                  <p className="text-xs text-[#9c9c9c] mt-1">{order.carrier} · {order.trackingNumber}</p>
                )}
                {order.status === "paid" && order.dispatchDeadline && (
                  <p className="text-xs text-[#9c9c9c] mt-1">
                    Ships by {new Date(order.dispatchDeadline).toLocaleDateString()} — sellers dispatch in 2 business days, always.
                  </p>
                )}
              </div>

              {notice && (
                <div className="mt-4 rounded-xl border border-emerald-900/50 bg-emerald-950/30 px-4 py-3 text-sm text-emerald-300">{notice}</div>
              )}

              <div className="mt-6 space-y-3">
                {order.status === "dispatched" && (
                  <button onClick={confirmDelivery} disabled={working}
                    className="w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3 disabled:opacity-50">
                    Confirm delivery
                  </button>
                )}
                {(order.status === "dispatched" || order.status === "delivered" || order.status === "payout_released") && !returnState && (
                  <>
                    {returnOpen && (
                      <div className="rounded-xl border border-[#2a2a2a] bg-[#0d0d0d] p-4 space-y-3 text-left">
                        <p className="text-xs font-semibold text-[#c9c9c9] uppercase tracking-wider">What happened?</p>
                        <div className="grid grid-cols-2 gap-2">
                          {RETURN_REASONS.map((r) => (
                            <button key={r.code} onClick={() => setReasonCode(r.code)}
                              className={`rounded-lg border px-3 py-2 text-xs text-left transition ${reasonCode === r.code ? "border-emerald-500 bg-emerald-950/40 text-emerald-300" : "border-[#2c2c2c] text-[#a9a9a9] hover:border-[#444]"}`}>
                              {r.label}
                            </button>
                          ))}
                        </div>
                        {reasonCode && RETURN_REASONS.find((r) => r.code === reasonCode)?.sellerFault && (
                          <p className="text-[11px] text-emerald-400/90">Seller fault — return shipping is on the seller, never you.</p>
                        )}
                        <textarea value={reasonText} onChange={(e) => setReasonText(e.target.value)} rows={2}
                          placeholder="Tell us more (optional) — what's wrong with it?"
                          className="w-full rounded-lg border border-[#2c2c2c] bg-[#111] px-3 py-2 text-sm placeholder:text-[#555] focus:outline-none focus:border-emerald-600" />
                        <div>
                          <p className="text-[11px] text-[#888] mb-1.5">Photos of the item as it is now — evidence speeds up the review. {evidence.length}/6</p>
                          <div className="flex items-center gap-2 flex-wrap">
                            {evidence.map((u) => (
                              <img key={u} src={u} alt="" className="h-14 w-14 rounded-lg object-cover border border-[#2c2c2c]" />
                            ))}
                            {evidence.length < 6 && (
                              <label className={`h-14 w-14 rounded-lg border border-dashed border-[#3c3c3c] flex items-center justify-center text-[#777] text-lg cursor-pointer hover:border-[#555] ${uploading ? "opacity-40 pointer-events-none" : ""}`}>
                                +
                                <input type="file" accept="image/jpeg,image/png,image/webp" className="hidden"
                                  onChange={(e) => { const f = e.target.files?.[0]; if (f) attachEvidence(f); e.target.value = ""; }} />
                              </label>
                            )}
                          </div>
                        </div>
                      </div>
                    )}
                    <button onClick={startReturn} disabled={working || uploading}
                      className="w-full rounded-xl border border-[#333] hover:border-[#555] text-[#c9c9c9] py-3 text-sm disabled:opacity-50">
                      {returnOpen ? (working ? "Submitting…" : "Submit return request") : "Start a return — 30 days, any reason"}
                    </button>
                  </>
                )}
              </div>

              {(order.status === "delivered" || order.status === "payout_released") && !rated && (
                <div className="mt-5 rounded-xl border border-[#2a2a2a] bg-[#0d0d0d] p-4">
                  <p className="text-xs font-semibold text-[#c9c9c9] uppercase tracking-wider">Rate this seller</p>
                  <p className="text-[11px] text-[#888] mt-1">ratings decide who keeps selling here — honest ones keep the marketplace clean.</p>
                  <div className="flex gap-1.5 mt-3">
                    {[1, 2, 3, 4, 5].map((s) => (
                      <button key={s} onClick={() => setStars(s)} aria-label={`${s} stars`}
                        className={`text-2xl transition ${s <= stars ? "text-amber-400" : "text-[#3a3a3a] hover:text-[#666]"}`}>
                        ★
                      </button>
                    ))}
                  </div>
                  {stars > 0 && (
                    <>
                      <textarea value={ratingBody} onChange={(e) => setRatingBody(e.target.value)} rows={2} maxLength={1000}
                        placeholder="How was the packing, the speed, the item itself? (optional)"
                        className="mt-3 w-full rounded-lg border border-[#2c2c2c] bg-[#111] px-3 py-2 text-sm placeholder:text-[#555] focus:outline-none focus:border-emerald-600" />
                      <button onClick={submitRating} disabled={working}
                        className="mt-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
                        {working ? "sending…" : "submit rating"}
                      </button>
                    </>
                  )}
                </div>
              )}
              {rated && (
                <p className="mt-4 text-xs text-emerald-400/90">rating in — thanks for keeping the marketplace honest.</p>
              )}
            </div>

            <p className="text-center text-xs text-[#666] mt-6">
              Something wrong? A human answers — <Link href="/contact" className="text-emerald-400">contact us</Link>.
            </p>
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}
