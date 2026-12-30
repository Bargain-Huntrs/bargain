"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import {
  getMarketplaceOrder, confirmMarketplaceDelivery, requestMarketplaceReturn,
  type MarketplaceOrder,
} from "@/lib/api";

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

  function load() {
    getMarketplaceOrder(id).then(setOrder).catch((e) => setError(e.message));
  }
  useEffect(load, [id]);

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

  async function startReturn() {
    setWorking(true);
    try {
      const r = await requestMarketplaceReturn(id);
      setReturnState(r.status);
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
                  <button onClick={startReturn} disabled={working}
                    className="w-full rounded-xl border border-[#333] hover:border-[#555] text-[#c9c9c9] py-3 text-sm disabled:opacity-50">
                    Start a return — 30 days, any reason
                  </button>
                )}
              </div>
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
