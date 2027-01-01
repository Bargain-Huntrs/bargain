"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import {
  getMyMarketplaceItems, getSellerOrders, getPayoutStatus, onboardPayouts,
  dispatchSellerOrder, boostMarketplaceItem, delistMarketplaceItem, marketplacePhotoUrl,
  getPartnerStatus, setPickupAddress, getSellerStanding,
  getSellerReturns,
  type SellerStanding, type AdminReturn,
  type MarketplaceItem, type MarketplaceOrder, type PickupAddress,
} from "@/lib/api";
import WarehouseTab from "./WarehouseTab";
import EarningsPanel from "./EarningsPanel";

const ORDER_STATUS: Record<string, string> = {
  created: "awaiting payment", paid: "SHIP IT NOW", dispatched: "in transit",
  delivered: "delivered", payout_released: "paid out", refunded: "refunded", cancelled: "cancelled",
};

export default function SellerDashboardClient() {
  const [token, setToken] = useState<string | null>(null);
  const [items, setItems] = useState<MarketplaceItem[]>([]);
  const [orders, setOrders] = useState<MarketplaceOrder[]>([]);
  const [payout, setPayout] = useState<{ onboarded: boolean; payoutsEnabled: boolean; throttled: boolean; provenOrders: number } | null>(null);
  const [tab, setTab] = useState<"earnings" | "orders" | "listings" | "warehouse">("earnings");
  const [dispatchForms, setDispatchForms] = useState<Record<string, { carrier: string; tracking: string }>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pickup, setPickup] = useState<PickupAddress | null>(null);
  const [pickupForm, setPickupForm] = useState({ street: "", city: "", state: "", zip: "", instructions: "" });
  const [pickupOpen, setPickupOpen] = useState(false);
  const [standing, setStanding] = useState<SellerStanding | null>(null);
  const [returns, setReturns] = useState<AdminReturn[]>([]);

  function load(t: string) {
    getMyMarketplaceItems(t).then(setItems).catch(() => {});
    getSellerOrders(t).then(setOrders).catch(() => {});
    getSellerReturns(t).then(setReturns).catch(() => {});
    getPayoutStatus(t).then(setPayout).catch(() => {});
    getSellerStanding(t).then(setStanding).catch(() => {});
    getPartnerStatus(t).then((ps) => {
      if (ps.pickupAddress) {
        setPickup(ps.pickupAddress);
        setPickupForm({
          street: ps.pickupAddress.street || "", city: ps.pickupAddress.city || "",
          state: ps.pickupAddress.state || "", zip: ps.pickupAddress.zip || "",
          instructions: ps.pickupAddress.instructions || "",
        });
      }
    }).catch(() => {});
  }

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/sell/listings";
      return;
    }
    setToken(t);
    load(t);
  }, []);

  async function startOnboarding() {
    if (!token) return;
    setBusy("onboard");
    try {
      const { onboardingUrl } = await onboardPayouts(token);
      window.location.href = onboardingUrl;
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "onboarding failed");
      setBusy(null);
    }
  }

  async function dispatch(orderId: string) {
    if (!token) return;
    const form = dispatchForms[orderId];
    if (!form?.carrier || !form?.tracking) {
      setNotice("carrier + tracking number — both, always. tracking is the evidence chain.");
      return;
    }
    setBusy(orderId);
    try {
      await dispatchSellerOrder(token, orderId, form.carrier, form.tracking);
      setNotice("dispatched — buyer notified.");
      load(token);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "dispatch failed");
    } finally {
      setBusy(null);
    }
  }

  async function boost(itemId: string) {
    if (!token) return;
    setBusy(itemId);
    try {
      const { checkoutUrl } = await boostMarketplaceItem(token, itemId);
      window.location.href = checkoutUrl;
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "boost failed");
      setBusy(null);
    }
  }

  async function delist(itemId: string) {
    if (!token) return;
    setBusy(itemId);
    try {
      await delistMarketplaceItem(token, itemId);
      load(token);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "delist failed");
    } finally {
      setBusy(null);
    }
  }

  async function savePickup() {
    if (!token) return;
    setBusy("pickup");
    try {
      const res = await setPickupAddress(token, pickupForm);
      setPickup(res.pickupAddress);
      setPickupOpen(false);
      setNotice(res.pickupAddress
        ? "pickup address saved — when same-day courier delivery reaches your area, your items qualify automatically."
        : "pickup address removed — courier delivery disabled for your items.");
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "could not save pickup address");
    } finally {
      setBusy(null);
    }
  }

  const awaitingDispatch = orders.filter((o) => o.status === "paid");

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-5xl mx-auto px-4 py-10">
        {standing && (
          <div className="mb-6 rounded-2xl border border-[#232323] bg-[#111] p-5">
            <div className="flex items-center justify-between flex-wrap gap-3">
              <div>
                <p className="text-[11px] uppercase tracking-wider text-[#777]">your standing</p>
                <p className={`text-xl font-black mt-0.5 ${
                  standing.standing === "good" ? "text-emerald-400" :
                  standing.standing === "warning" ? "text-amber-400" :
                  standing.standing === "throttled" ? "text-orange-400" : "text-red-400"
                }`}>
                  {standing.standing === "good" ? "● good standing" :
                   standing.standing === "warning" ? "● warning" :
                   standing.standing === "throttled" ? "● throttled" :
                   standing.standing === "suspended" ? "● suspended" : "● " + standing.standing}
                </p>
              </div>
              {standing.feedPenalty > 0 && (
                <p className="text-xs text-orange-300/90 max-w-56">
                  the feed is showing your listings {Math.round(standing.feedPenalty * 100)}% less until metrics recover
                </p>
              )}
              {standing.metrics.orders < (standing.thresholds?.min_orders_for_grading ?? 5) && (
                <p className="text-xs text-[#888] max-w-56">new-seller benefit of the doubt — grades start counting at {standing.thresholds?.min_orders_for_grading ?? 5} orders</p>
              )}
            </div>
            <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl bg-[#0d0d0d] border border-[#1f1f1f] p-3">
                <p className="text-[10px] uppercase tracking-wider text-[#666]">ship on time</p>
                <p className={`text-lg font-bold mt-0.5 ${standing.metrics.shipOnTimeRate == null ? "text-[#888]" : standing.metrics.shipOnTimeRate >= (standing.thresholds?.ship_on_time_min ?? 0.95) ? "text-emerald-400" : "text-red-400"}`}>
                  {standing.metrics.shipOnTimeRate == null ? "—" : Math.round(standing.metrics.shipOnTimeRate * 100) + "%"}
                </p>
                <p className="text-[10px] text-[#555]">floor {Math.round((standing.thresholds?.ship_on_time_min ?? 0.95) * 100)}%</p>
              </div>
              <div className="rounded-xl bg-[#0d0d0d] border border-[#1f1f1f] p-3">
                <p className="text-[10px] uppercase tracking-wider text-[#666]">buyer rating</p>
                <p className={`text-lg font-bold mt-0.5 ${standing.metrics.ratingAvg == null ? "text-[#888]" : standing.metrics.ratingAvg >= (standing.thresholds?.rating_min ?? 4) ? "text-emerald-400" : "text-amber-400"}`}>
                  {standing.metrics.ratingAvg == null ? "—" : standing.metrics.ratingAvg.toFixed(1) + "★"}
                </p>
                <p className="text-[10px] text-[#555]">{standing.metrics.ratingCount} rating{standing.metrics.ratingCount === 1 ? "" : "s"}</p>
              </div>
              <div className="rounded-xl bg-[#0d0d0d] border border-[#1f1f1f] p-3">
                <p className="text-[10px] uppercase tracking-wider text-[#666]">not-as-described</p>
                <p className={`text-lg font-bold mt-0.5 ${standing.metrics.inadRate == null ? "text-[#888]" : standing.metrics.inadRate <= (standing.thresholds?.inad_max ?? 0.02) ? "text-emerald-400" : "text-red-400"}`}>
                  {standing.metrics.inadRate == null ? "—" : Math.round(standing.metrics.inadRate * 100) + "%"}
                </p>
                <p className="text-[10px] text-[#555]">cap {Math.round((standing.thresholds?.inad_max ?? 0.02) * 100)}% — the trust killer, weighed double</p>
              </div>
              <div className="rounded-xl bg-[#0d0d0d] border border-[#1f1f1f] p-3">
                <p className="text-[10px] uppercase tracking-wider text-[#666]">cancellations</p>
                <p className={`text-lg font-bold mt-0.5 ${standing.metrics.cancelRate == null ? "text-[#888]" : standing.metrics.cancelRate <= 0.05 ? "text-emerald-400" : "text-amber-400"}`}>
                  {standing.metrics.cancelRate == null ? "—" : Math.round(standing.metrics.cancelRate * 100) + "%"}
                </p>
                <p className="text-[10px] text-[#555]">{standing.metrics.orders} lifetime orders</p>
              </div>
            </div>
            <p className="mt-3 text-[11px] text-[#666]">
              the rules: ship by the deadline on every order, describe flaws honestly (photos protect you), don&apos;t cancel on buyers.
              warning → throttled → suspended is the ladder; fix the metric and the grade recovers on its own.
            </p>
          </div>
        )}
        <div className="flex items-center justify-between flex-wrap gap-3">
          <h1 className="text-2xl font-bold">Seller dashboard</h1>
          <Link href="/sell/new" className="rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-5 py-2.5 text-sm">
            + list a find
          </Link>
        </div>

        {/* payout rail status — the money plumbing, front and center */}
        {payout && (
          <div className={`mt-5 rounded-2xl border px-5 py-4 ${payout.payoutsEnabled ? "border-emerald-900/50 bg-emerald-950/20" : "border-amber-900/50 bg-amber-950/20"}`}>
            {payout.payoutsEnabled ? (
              <p className="text-sm text-emerald-300">
                Payouts live — money lands in your bank after delivery confirmation.
                {payout.throttled && ` Building track record: ${payout.provenOrders}/10 proven orders.`}
              </p>
            ) : (
              <div className="flex items-center justify-between flex-wrap gap-3">
                <p className="text-sm text-amber-300">Connect your bank to get paid — 3 minutes, powered by Stripe.</p>
                <button onClick={startOnboarding} disabled={busy === "onboard"}
                  className="rounded-lg bg-amber-500 hover:bg-amber-400 text-black font-bold px-4 py-2 text-sm disabled:opacity-50">
                  {busy === "onboard" ? "opening…" : "connect bank"}
                </button>
              </div>
            )}
          </div>
        )}

        {/* courier pickup — the same-day moat, opt-in */}
        <div className="mt-4 rounded-2xl border border-[#232323] bg-[#111] px-5 py-4">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div>
              <p className="text-sm font-semibold text-[#e5e5e5]">
                Same-day courier pickup {pickup ? <span className="text-emerald-400">— active</span> : <span className="text-[#777]">— not set up</span>}
              </p>
              <p className="text-xs text-[#888] mt-1 max-w-xl">
                {pickup
                  ? `Couriers collect from ${pickup.street}, ${pickup.city}. When a buyer near you checks out, their order can arrive the same day — no boxes, no post office, no carrier labels.`
                  : "Add where a courier should collect your sold items. Buyers near you get same-day delivery — you skip the post office entirely. Optional; everything ships by carrier either way."}
              </p>
            </div>
            <button onClick={() => setPickupOpen(!pickupOpen)}
              className="rounded-lg bg-[#1c1c1c] hover:bg-[#252525] border border-[#2e2e2e] px-4 py-2 text-sm font-medium">
              {pickupOpen ? "close" : pickup ? "edit pickup address" : "set pickup address"}
            </button>
          </div>
          {pickupOpen && (
            <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
              {([
                ["street", "street address", "123 Peachtree St"],
                ["city", "city", "Atlanta"],
                ["state", "state", "GA"],
                ["zip", "zip", "30303"],
              ] as const).map(([key, label, ph]) => (
                <label key={key} className="block">
                  <span className="text-xs text-[#888]">{label}</span>
                  <input value={pickupForm[key]} placeholder={ph}
                    onChange={(e) => setPickupForm({ ...pickupForm, [key]: e.target.value })}
                    className="mt-1 w-full rounded-lg bg-[#0d0d0d] border border-[#2a2a2a] px-3 py-2 text-sm outline-none focus:border-emerald-700" />
                </label>
              ))}
              <label className="block sm:col-span-2">
                <span className="text-xs text-[#888]">pickup instructions (optional — gate code, ring twice, …)</span>
                <input value={pickupForm.instructions}
                  onChange={(e) => setPickupForm({ ...pickupForm, instructions: e.target.value })}
                  className="mt-1 w-full rounded-lg bg-[#0d0d0d] border border-[#2a2a2a] px-3 py-2 text-sm outline-none focus:border-emerald-700" />
              </label>
              <div className="sm:col-span-2 flex gap-2">
                <button onClick={savePickup} disabled={busy === "pickup"}
                  className="rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-4 py-2 text-sm disabled:opacity-50">
                  {busy === "pickup" ? "saving…" : "save pickup address"}
                </button>
                {pickup && (
                  <button onClick={async () => {
                    const cleared = { street: "", city: "", state: "", zip: "", instructions: "" };
                    setPickupForm(cleared);
                    setBusy("pickup");
                    try {
                      const res = await setPickupAddress(token!, cleared);
                      setPickup(res.pickupAddress);
                      setPickupOpen(false);
                      setNotice("pickup address removed — courier delivery disabled for your items.");
                    } catch { setNotice("could not remove pickup address"); } finally { setBusy(null); }
                  }}
                    className="rounded-lg border border-[#2e2e2e] px-4 py-2 text-sm text-[#999] hover:text-white">
                    remove — carrier only
                  </button>
                )}
              </div>
            </div>
          )}
        </div>

        {notice && (
          <div className="mt-4 rounded-xl border border-[#333] bg-[#141414] px-4 py-3 text-sm text-[#c9c9c9]">{notice}</div>
        )}

        {/* tabs */}
        <div className="mt-6 flex gap-2">
          {(["earnings", "orders", "listings", "warehouse"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${tab === t ? "bg-emerald-500 text-black" : "bg-[#161616] text-[#9c9c9c] border border-[#232323]"}`}>
              {t === "orders" ? `Orders${awaitingDispatch.length ? ` (${awaitingDispatch.length} to ship)` : ""}` : t === "earnings" ? "Earnings" : t === "warehouse" ? "Warehouse" : "Listings"}
            </button>
          ))}
        </div>

        {tab === "earnings" && token && (
          <EarningsPanel token={token} />
        )}

        {tab === "warehouse" && token && (
          <WarehouseTab token={token} items={items} />
        )}

                {returns.length > 0 && (
          <div className="mb-6 rounded-2xl border border-amber-900/40 bg-[#141414] p-4">
            <p className="text-xs font-bold uppercase tracking-wider text-amber-300/90 mb-2">
              returns against your sales ({returns.filter((r) => r.status !== "refunded" && r.status !== "denied").length} open)
            </p>
            <div className="space-y-2">
              {returns.slice(0, 5).map((r) => (
                <div key={r.id} className="flex items-center gap-3 text-xs">
                  {r.itemPhotos?.[0] && <img src={r.itemPhotos[0]} alt="" className="h-9 w-9 rounded-lg object-cover shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <p className="truncate text-[#d9d9d9]">{r.itemTitle || "item"}</p>
                    <p className="text-[#888]">{r.reasonCode?.replace(/_/g, " ") || "return"} · <span className={r.status === "refunded" ? "text-emerald-400" : r.status === "denied" ? "text-red-400" : "text-amber-300"}>{r.status}</span>{r.shippingPaidBy === "seller" ? " · return shipping on you" : ""}</p>
                  </div>
                  <span className="text-[#777] shrink-0">{r.requestedAt ? new Date(r.requestedAt).toLocaleDateString() : ""}</span>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-[#777] mt-2">returns review is human on both sides — nothing debits without evidence getting read.</p>
          </div>
        )}

{tab === "orders" && (
          <div className="mt-4 space-y-3">
            {orders.length === 0 && (
              <p className="text-sm text-[#777] py-10 text-center">No orders yet — when the feed sells something, it lands here.</p>
            )}
            {orders.map((o) => (
              <div key={o.id} className="rounded-2xl border border-[#232323] bg-[#111] p-5">
                <div className="flex items-start justify-between gap-4 flex-wrap">
                  <div>
                    <p className="font-semibold">{o.itemTitle || `Order ${o.id.slice(0, 8)}`}</p>
                    <p className="text-xs text-[#888] mt-0.5">
                      ${o.totalPrice.toFixed(2)} · your payout ${o.sellerPayoutAmount?.toFixed(2) ?? "—"}
                    </p>
                    <p className={`text-xs mt-1 font-semibold ${o.status === "paid" ? "text-emerald-400" : "text-[#9c9c9c]"}`}>
                      {o.fulfillmentTier === "same_day" && o.status === "paid" ? "COURIER PICKUP — pack it, no label needed" : ORDER_STATUS[o.status] || o.status}
                      {o.status === "paid" && o.dispatchDeadline && (
                        <span className="text-[#888] font-normal"> — ships by {new Date(o.dispatchDeadline).toLocaleDateString()}</span>
                      )}
                    </p>
                  </div>
                </div>
                {o.status === "paid" && o.shippingAddress && (
                  <div className="mt-3 rounded-xl bg-[#0d0d0d] border border-[#222] px-4 py-3 text-sm">
                    <p className="text-[11px] uppercase tracking-wider text-[#777] mb-1">{o.fulfillmentTier === "same_day" ? "courier delivers to" : "ship to"}</p>
                    <p>{o.shippingAddress.name}</p>
                    <p className="text-[#9c9c9c]">{o.shippingAddress.line1}{o.shippingAddress.line2 ? `, ${o.shippingAddress.line2}` : ""}</p>
                    <p className="text-[#9c9c9c]">{o.shippingAddress.city}, {o.shippingAddress.state} {o.shippingAddress.postal_code}</p>
                  </div>
                )}
                {o.status === "paid" && o.fulfillmentTier === "same_day" && (
                  <div className="mt-3 rounded-xl border border-emerald-900/50 bg-emerald-950/20 px-4 py-3 text-sm text-emerald-300">
                    A courier is being dispatched to your pickup address — pack the item and have it ready. No carrier label, no post office.
                  </div>
                )}
                {o.status === "paid" && o.fulfillmentTier !== "same_day" && (
                  <div className="mt-3 flex gap-2 flex-wrap">
                    <input placeholder="carrier (usps, ups, fedex…)"
                      value={dispatchForms[o.id]?.carrier || ""}
                      onChange={(e) => setDispatchForms((p) => ({ ...p, [o.id]: { ...p[o.id], carrier: e.target.value, tracking: p[o.id]?.tracking || "" } }))}
                      className="rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm w-44 focus:outline-none focus:border-emerald-500" />
                    <input placeholder="tracking number"
                      value={dispatchForms[o.id]?.tracking || ""}
                      onChange={(e) => setDispatchForms((p) => ({ ...p, [o.id]: { carrier: p[o.id]?.carrier || "", tracking: e.target.value } }))}
                      className="rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2 text-sm flex-1 min-w-44 focus:outline-none focus:border-emerald-500" />
                    <button onClick={() => dispatch(o.id)} disabled={busy === o.id}
                      className="rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black font-bold px-4 py-2 text-sm disabled:opacity-50">
                      {busy === o.id ? "…" : "mark shipped"}
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === "listings" && (
          <div className="mt-4 space-y-3">
            {items.length === 0 && (
              <div className="text-center py-10">
                <p className="text-sm text-[#777]">Nothing listed yet.</p>
                <Link href="/sell/new" className="text-emerald-400 text-sm">list your first find →</Link>
              </div>
            )}
            {items.map((item) => (
              <div key={item.id} className="rounded-2xl border border-[#232323] bg-[#111] p-4 flex gap-4">
                <div className="w-20 h-20 rounded-xl overflow-hidden bg-[#1a1a1a] shrink-0">
                  {item.photos?.[0] && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={marketplacePhotoUrl(item.photos[0])} alt="" className="w-full h-full object-cover" />
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-semibold truncate">{item.title}</p>
                  <p className="text-xs text-[#888] mt-0.5">
                    ${item.price.toFixed(2)} · {item.status}
                    {item.boosted && <span className="text-emerald-400"> · boosted</span>}
                    {item.comps?.median != null && <span> · comps ${item.comps.median.toFixed(2)}</span>}
                  </p>
                  {item.saleFormat === "auction" && item.auction && (
                    <p className="text-xs mt-1 flex items-center gap-1.5">
                      <span className={`inline-block w-1.5 h-1.5 rounded-full ${item.auction.ended ? "bg-[#555]" : "bg-amber-400 animate-pulse"}`} />
                      <span className="text-amber-300/90 font-semibold">
                        auction · {item.auction.bidCount ?? 0} bid{(item.auction.bidCount ?? 0) === 1 ? "" : "s"} · high ${(item.auction.currentBid ?? item.auction.startBid ?? 0).toFixed(2)}
                      </span>
                      {!item.auction.ended && item.auction.endAt && (
                        <span className="text-[#777]">
                          · closes {new Date(item.auction.endAt).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
                        </span>
                      )}
                      {item.auction.ended && <span className="text-[#777]">· ended</span>}
                    </p>
                  )}
                  {item.statusNote && <p className="text-xs text-amber-400 mt-1">{item.statusNote}</p>}
                  <div className="flex gap-2 mt-2 flex-wrap">
                    {item.status === "live" && (
                      <>
                        {!item.boosted && (
                          <button onClick={() => boost(item.id)} disabled={busy === item.id}
                            className="rounded-lg border border-emerald-500/50 text-emerald-400 px-3 py-1.5 text-xs hover:bg-emerald-500/10 disabled:opacity-50">
                            boost · 72h for $5
                          </button>
                        )}
                        <button onClick={() => delist(item.id)} disabled={busy === item.id}
                          className="rounded-lg border border-[#333] text-[#9c9c9c] px-3 py-1.5 text-xs hover:border-[#555] disabled:opacity-50">
                          delist
                        </button>
                        <Link href={`/marketplace/item/${item.id}`} className="rounded-lg border border-[#333] text-[#9c9c9c] px-3 py-1.5 text-xs hover:border-[#555]">
                          view
                        </Link>
                      </>
                    )}
                    {item.status === "draft" && (
                      <Link href={`/sell/new?item=${item.id}`} className="rounded-lg bg-emerald-500 text-black font-bold px-3 py-1.5 text-xs">
                        finish listing
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
