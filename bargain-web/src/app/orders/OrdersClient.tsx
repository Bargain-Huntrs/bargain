"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { getMyOrders, type MarketplaceOrder } from "@/lib/api";
import { authService } from "@/lib/authService";

const STATUS_LABEL: Record<string, string> = {
  created: "awaiting payment",
  paid: "paid — seller is packing it",
  dispatched: "on its way",
  delivered: "delivered",
  payout_released: "delivered",
  cancelled: "cancelled",
  refunded: "refunded",
  returned: "returned",
};

export default function OrdersClient() {
  const [orders, setOrders] = useState<MarketplaceOrder[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = authService.getToken();
    if (!token) { window.location.href = "/login?next=/orders"; return; }
    getMyOrders(token).then(setOrders).catch((e) => setError(e.message));
  }, []);

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-2xl mx-auto px-4 py-10">
        <h1 className="text-2xl font-bold">Your orders</h1>
        <p className="text-sm text-[#9c9c9c] mt-1 mb-8">track, confirm delivery, start a return — all from the order page.</p>
        {error && <p className="text-red-400 text-sm">{error}</p>}
        {!orders && !error && <div className="space-y-3">{[0, 1].map((i) => <div key={i} className="h-20 rounded-2xl bg-[#141414] animate-pulse" />)}</div>}
        {orders && orders.length === 0 && (
          <div className="rounded-2xl border border-[#232323] bg-[#111] p-8 text-center">
            <p className="text-[#9c9c9c] text-sm">nothing yet — the feed is full of finds priced under what they&apos;re worth.</p>
            <Link href="/" className="inline-block mt-4 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400">open the feed</Link>
          </div>
        )}
        {orders && orders.length > 0 && (
          <div className="space-y-3">
            {orders.map((o) => (
              <Link key={o.id} href={`/marketplace/order/${o.id}`}
                className="flex items-center gap-4 rounded-2xl border border-[#232323] bg-[#111] p-4 hover:border-[#3a3a3a] transition">
                {o.itemPhotos?.[0] ? (
                  <img src={o.itemPhotos[0]} alt="" className="h-14 w-14 rounded-xl object-cover shrink-0" />
                ) : (
                  <div className="h-14 w-14 rounded-xl bg-[#1a1a1a] shrink-0" />
                )}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold truncate">{o.itemTitle || "marketplace order"}</p>
                  <p className="text-xs text-emerald-400 mt-0.5">{STATUS_LABEL[o.status] || o.status}</p>
                </div>
                <div className="text-right shrink-0">
                  <p className="text-sm font-bold">${o.totalPrice.toFixed(2)}</p>
                  <p className="text-[11px] text-[#777]">{o.createdAt ? new Date(o.createdAt).toLocaleDateString() : ""}</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
