"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import {
  createMarketplaceItem, uploadMarketplacePhoto, priceCheckMarketplaceItem,
  importMarketplaceUrl, importMarketplacePhotos, uploadItemMedia,
  publishMarketplaceItem, updateMarketplaceItem, marketplacePhotoUrl, siDraftMarketplaceItem,
  getMarketplacePartnerStatus,
} from "@/lib/api";

type Step = "details" | "photos" | "price" | "publish";

const CONDITIONS = [
  ["new", "New"], ["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["for_parts", "For parts"],
];

export default function NewListingClient() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [step, setStep] = useState<Step>("details");
  const [itemId, setItemId] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [condition, setCondition] = useState("good");
  const [category, setCategory] = useState("");
  const [price, setPrice] = useState("");
  const [inventoryType, setInventoryType] = useState<"one_of_one" | "commodity">("one_of_one");
  const [quantity, setQuantity] = useState("1");
  const [variants, setVariants] = useState<{ label: string; price: string; quantity: string }[]>([]);
  const [photos, setPhotos] = useState<string[]>([]);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [voiceoverUrl, setVoiceoverUrl] = useState<string | null>(null);
  const [saleFormat, setSaleFormat] = useState<"buy_now" | "auction">("buy_now");
  const [startBid, setStartBid] = useState("");
  const [durationHours, setDurationHours] = useState("72");
  const [dropMode, setDropMode] = useState<"now" | "scheduled">("now");
  const [dropTime, setDropTime] = useState("");
  const [comps, setComps] = useState<{ median?: number | null; p25?: number | null; p75?: number | null; count?: number | null } | null>(null);

  const [siPolished, setSiPolished] = useState(false);
  const [importUrl, setImportUrl] = useState("");
  const [importedImages, setImportedImages] = useState<string[]>([]);
  const [importedFrom, setImportedFrom] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [importNote, setImportNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/sell/new";
      return;
    }
    setToken(t);
    // partner gate up front — never let a seller invest in a listing before
    // hitting the approval wall. not approved → the apply surface, which
    // knows what to do with every state (not_applied/pending/suspended).
    getMarketplacePartnerStatus(t).then((s) => {
      if (s.status !== "approved") {
        window.location.href = "/sell/apply";
      }
    }).catch(() => { /* status unreadable — the API's own 403 still guards creation */ });
  }, []);

  async function pullFromUrl() {
    if (!token || importing) return;
    const url = importUrl.trim();
    if (!/^https?:\/\/.+\..+/.test(url)) {
      setImportNote("paste a full link — https://…");
      return;
    }
    setImporting(true); setImportNote(null); setError(null);
    try {
      const res = await importMarketplaceUrl(token, url);
      if (res.title) setTitle(res.title);
      if (res.description) setDescription(res.description);
      if (res.price) setPrice(res.price.toFixed(2));
      if (res.category) setCategory(res.category);
      setImportedImages(res.images || []);
      setImportedFrom(res.retailer || res.sourceUrl);
      setImportNote(`pulled from ${res.retailer || "the link"} — check everything, then hit next`);
    } catch (e) {
      setImportNote(e instanceof Error ? e.message : "couldn't read that link — type the details instead");
    } finally { setImporting(false); }
  }

  async function createDraft() {
    if (!token) return;
    if (title.trim().length < 4) { setError("Give it a real title — buyers scan these in the feed."); return; }
    setBusy(true); setError(null);
    try {
      const item = await createMarketplaceItem(token, {
        title: title.trim(), description: description.trim() || undefined,
        category: category.trim() || undefined, condition,
        price: parseFloat(price) || 1, inventory_type: inventoryType,
        quantity: inventoryType === "commodity" ? Math.max(1, parseInt(quantity) || 1) : 1,
        variants: inventoryType === "commodity" && variants.length
          ? variants.filter((v) => v.label.trim()).map((v) => ({
              label: v.label.trim(),
              price: v.price ? parseFloat(v.price) : undefined,
              quantity: Math.max(0, parseInt(v.quantity) || 0),
            }))
          : undefined,
      });
      setItemId(item.id);
      setStep("photos");
      // SI writes the real listing from the rough notes in the background —
      // by the time photos are done, the copy is waiting. Failure is silent:
      // the seller's own words stay, nothing breaks.
      if (importedImages.length > 0) {
        // imported copy is already real product content — SI drafting rough-notes
        // over it would be a downgrade. pull the source photos instead.
        importMarketplacePhotos(token, item.id, importedImages.slice(0, 4)).then((res) => {
          if (res?.photos) setPhotos(res.photos);
        }).catch(() => { /* photos can still be shot manually */ });
      } else {
        siDraftMarketplaceItem(token, item.id).then((res) => {
          if (res?.item) {
            if (res.item.title) setTitle(res.item.title);
            if (res.item.description) setDescription(res.item.description);
            setSiPolished(true);
          }
        }).catch(() => { /* rough copy stands — never block the flow */ });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "failed");
    } finally { setBusy(false); }
  }

  async function uploadPhoto(file: File) {
    if (!token || !itemId) return;
    setBusy(true); setError(null);
    try {
      const res = await uploadMarketplacePhoto(token, itemId, file);
      setPhotos(res.photos || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "upload failed");
    } finally { setBusy(false); }
  }

  async function uploadMedia(kind: "video" | "voiceover", file: File) {
    if (!token || !itemId) return;
    setBusy(true); setError(null);
    try {
      const res = await uploadItemMedia(token, itemId, kind, file);
      if (res.videoUrl) setVideoUrl(res.videoUrl);
      if (res.voiceoverUrl) setVoiceoverUrl(res.voiceoverUrl);
    } catch (e) {
      setError(e instanceof Error ? e.message : "upload failed");
    } finally { setBusy(false); }
  }

  async function runPriceCheck() {
    if (!token || !itemId) return;
    setBusy(true); setError(null);
    try {
      const c = await priceCheckMarketplaceItem(token, itemId);
      setComps(c);
      if (c?.median && (!price || price === "0")) setPrice(c.median.toFixed(2));
    } catch (e) {
      setError(e instanceof Error ? e.message : "price check failed");
    } finally { setBusy(false); }
  }

  async function publish() {
    if (!token || !itemId) return;
    setBusy(true); setError(null);
    try {
      const pubPatch: Parameters<typeof updateMarketplaceItem>[2] = { title: title.trim(), description: description.trim() };
      if (dropMode === "scheduled" && dropTime) {
        // datetime-local is local time; the backend drops on utc — convert honestly
        pubPatch.drop_at = new Date(dropTime).toISOString();
      }
      await updateMarketplaceItem(token, itemId, pubPatch);
      await publishMarketplaceItem(token, itemId);
      router.push("/sell/listings?published=1");
    } catch (e) {
      const msg = e instanceof Error ? e.message : "publish failed";
      if (/agreement/i.test(msg)) {
        setError("__AGREEMENT__");
      } else {
        setError(msg);
      }
      setBusy(false);
    }
  }

  const inputCls = "w-full rounded-xl bg-[#141414] border border-[#2a2a2a] px-4 py-3 text-sm focus:outline-none focus:border-emerald-500";

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-xl mx-auto px-4 py-10">
        {/* progress — the 60-second promise made visible */}
        <div className="flex gap-1.5 mb-8">
          {(["details", "photos", "price", "publish"] as Step[]).map((s, i) => (
            <div key={s} className={`h-1 flex-1 rounded-full ${(["details","photos","price","publish"] as Step[]).indexOf(step) >= i ? "bg-emerald-500" : "bg-[#232323]"}`} />
          ))}
        </div>

        {error && error !== "__AGREEMENT__" && (
          <div className="mb-4 rounded-xl border border-red-900/50 bg-red-950/30 px-4 py-3 text-sm text-red-300">{error}</div>
        )}
        {error === "__AGREEMENT__" && (
          <div className="mb-4 rounded-xl border border-amber-900/50 bg-amber-950/30 px-4 py-3 text-sm text-amber-200">
            One thing first — read and accept the{" "}
            <a href="/sell/agreement" className="font-bold underline underline-offset-2">Partner Seller Agreement</a>.
            One click, then come straight back and publish.
          </div>
        )}

        {step === "details" && (
          <div>
            <h1 className="text-2xl font-bold">What did you find?</h1>
            <p className="text-sm text-[#9c9c9c] mt-1 mb-6">60 seconds. The machine handles the rest.</p>
            <div className="space-y-4">
              {/* the seamless path — the product already exists somewhere on the
                  internet, so typing it all again is wasted motion. paste, pull, review. */}
              <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-3">
                <div className="flex gap-2">
                  <input className={`${inputCls} flex-1 !bg-[#0f0f0f]`} placeholder="paste the product link — amazon, walmart, anywhere"
                    value={importUrl} onChange={(e) => setImportUrl(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter") pullFromUrl(); }} />
                  <button onClick={pullFromUrl} disabled={importing || !importUrl.trim()}
                    className="shrink-0 rounded-xl bg-emerald-500 px-4 text-sm font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
                    {importing ? "pulling…" : "pull it"}
                  </button>
                </div>
                {importNote && <p className="mt-2 text-xs text-emerald-300/90">{importNote}</p>}
                {!importNote && <p className="mt-2 text-xs text-[#888]">already online somewhere? we&apos;ll pull the title, photos, price and details — you review before anything goes live</p>}
              </div>
              {importedFrom && (
                <p className="text-xs text-amber-400/80 -mt-1">⚠ imported photos are the retailer&apos;s — fine for a commodity item you&apos;re reselling new-in-box, but a one-of-one find still needs YOUR real photos. that&apos;s the trust contract.</p>
              )}
              <div className="rounded-xl border border-[#2a2a2a] bg-[#0f0f0f] p-3 space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-[#c9c9c9]">one-of-one find, or multiple of the same new item?</p>
                  <div className="flex rounded-lg overflow-hidden border border-[#2c2c2c] text-xs">
                    <button type="button" onClick={() => setInventoryType("one_of_one")}
                      className={`px-3 py-1.5 ${inventoryType === "one_of_one" ? "bg-emerald-500 text-black font-bold" : "text-[#999]"}`}>one-of-one</button>
                    <button type="button" onClick={() => setInventoryType("commodity")}
                      className={`px-3 py-1.5 ${inventoryType === "commodity" ? "bg-emerald-500 text-black font-bold" : "text-[#999]"}`}>multi-stock</button>
                  </div>
                </div>
                {inventoryType === "commodity" && (
                  <>
                    <div className="flex items-center gap-2">
                      <label className="text-xs text-[#999] shrink-0">how many in stock</label>
                      <input className={`${inputCls} !w-24`} inputMode="numeric" value={quantity}
                        onChange={(e) => setQuantity(e.target.value.replace(/[^0-9]/g, ""))} />
                    </div>
                    <div>
                      <div className="flex items-center justify-between mb-1.5">
                        <p className="text-xs text-[#999]">variants — sizes, colors, configurations <span className="text-[#666]">(optional)</span></p>
                        <button type="button" onClick={() => setVariants((vs) => [...vs, { label: "", price: "", quantity: "" }])}
                          className="text-xs text-emerald-400 hover:text-emerald-300">+ add variant</button>
                      </div>
                      {variants.map((v, i) => (
                        <div key={i} className="flex gap-2 mb-2">
                          <input className={`${inputCls} flex-1 !py-2 text-xs`} placeholder="e.g. Blue / Large"
                            value={v.label} onChange={(e) => setVariants((vs) => vs.map((x, xi) => xi === i ? { ...x, label: e.target.value } : x))} maxLength={80} />
                          <input className={`${inputCls} !w-20 !py-2 text-xs`} placeholder="$ price" inputMode="decimal"
                            value={v.price} onChange={(e) => setVariants((vs) => vs.map((x, xi) => xi === i ? { ...x, price: e.target.value.replace(/[^0-9.]/g, "") } : x))} />
                          <input className={`${inputCls} !w-16 !py-2 text-xs`} placeholder="qty" inputMode="numeric"
                            value={v.quantity} onChange={(e) => setVariants((vs) => vs.map((x, xi) => xi === i ? { ...x, quantity: e.target.value.replace(/[^0-9]/g, "") } : x))} />
                          <button type="button" onClick={() => setVariants((vs) => vs.filter((_, xi) => xi !== i))}
                            className="text-[#666] hover:text-red-400 text-xs px-1">×</button>
                        </div>
                      ))}
                      {variants.length > 0 && <p className="text-[11px] text-[#666]">blank price = uses the listing price. quantities across variants should add up to stock.</p>}
                    </div>
                  </>
                )}
              </div>
              <input className={inputCls} placeholder="title — what is it, plainly" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
              <textarea className={`${inputCls} min-h-24`} placeholder="details a buyer would ask about — flaws included, honesty sells" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
              <div className="grid grid-cols-2 gap-3">
                <select className={inputCls} value={condition} onChange={(e) => setCondition(e.target.value)}>
                  {CONDITIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
                <input className={inputCls} placeholder="category (optional)" value={category} onChange={(e) => setCategory(e.target.value)} maxLength={60} />
              </div>
              <button onClick={createDraft} disabled={busy}
                className="w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3.5 disabled:opacity-50">
                {busy ? "…" : "next — photos"}
              </button>
            </div>
          </div>
        )}

        {step === "photos" && (
          <div>
            <h1 className="text-2xl font-bold">4 photos, real ones</h1>
            <p className="text-sm text-[#9c9c9c] mt-1 mb-6">No stock photos on one-of-one finds — that&apos;s the trust contract. Show flaws honestly; it sells faster.</p>
            <div className="grid grid-cols-2 gap-3">
              {photos.map((p, i) => (
                <div key={i} className="aspect-square rounded-xl overflow-hidden border border-[#2a2a2a]">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={marketplacePhotoUrl(p)} alt="" className="w-full h-full object-cover" />
                </div>
              ))}
              {photos.length < 4 && (
                <button onClick={() => fileRef.current?.click()} disabled={busy}
                  className="aspect-square rounded-xl border-2 border-dashed border-[#333] hover:border-emerald-500/50 flex flex-col items-center justify-center text-[#777] hover:text-emerald-400 transition-colors disabled:opacity-50">
                  <span className="text-3xl">+</span>
                  <span className="text-xs mt-1">{busy ? "uploading…" : `photo ${photos.length + 1} of 4`}</span>
                </button>
              )}
            </div>
            <input ref={fileRef} type="file" accept="image/*" className="hidden"
              onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadPhoto(f); e.target.value = ""; }} />
            {/* motion + voice — the feed is TikTok-shaped, so a listing with
                video or the seller's own voice IS the native card. optional but
                it's the difference between a photo and a post. */}
            <div className="mt-5 rounded-xl border border-[#2a2a2a] bg-[#0f0f0f] p-3.5 space-y-3">
              <p className="text-xs font-semibold text-[#c9c9c9]">make it a post, not a photo <span className="text-[#666] font-normal">(optional)</span></p>
              <div className="grid grid-cols-2 gap-2">
                <label className={`rounded-xl border border-dashed px-3 py-3 text-center cursor-pointer transition-colors ${videoUrl ? "border-emerald-500/50 text-emerald-300" : "border-[#3a3a3a] text-[#999] hover:border-emerald-500/40 hover:text-emerald-400"}`}>
                  <span className="block text-lg">🎬</span>
                  <span className="block text-xs mt-1">{videoUrl ? "video attached ✓" : "add video"}</span>
                  <span className="block text-[10px] text-[#666] mt-0.5">{videoUrl ? "tap to replace" : "plays in the feed"}</span>
                  <input type="file" accept="video/mp4,video/quicktime,video/webm" className="hidden"
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadMedia("video", f); e.target.value = ""; }} />
                </label>
                <label className={`rounded-xl border border-dashed px-3 py-3 text-center cursor-pointer transition-colors ${voiceoverUrl ? "border-emerald-500/50 text-emerald-300" : "border-[#3a3a3a] text-[#999] hover:border-emerald-500/40 hover:text-emerald-400"}`}>
                  <span className="block text-lg">🎙</span>
                  <span className="block text-xs mt-1">{voiceoverUrl ? "voiceover attached ✓" : "add voiceover"}</span>
                  <span className="block text-[10px] text-[#666] mt-0.5">{voiceoverUrl ? "tap to replace" : "your voice sells it"}</span>
                  <input type="file" accept="audio/mpeg,audio/mp4,audio/x-m4a,audio/wav,audio/webm,audio/ogg,audio/aac" className="hidden"
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadMedia("voiceover", f); e.target.value = ""; }} />
                </label>
              </div>
              {(videoUrl || voiceoverUrl) && (
                <p className="text-[11px] text-emerald-300/80">motion plays muted in the feed — buyers tap for sound, exactly like tiktok.</p>
              )}
            </div>

            <button onClick={() => { setStep("price"); runPriceCheck(); }} disabled={photos.length === 0 || busy}
              className="mt-6 w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3.5 disabled:opacity-50">
              next — the oracle prices it
            </button>
          </div>
        )}

        {step === "price" && (
          <div>
            <h1 className="text-2xl font-bold">The oracle speaks</h1>
            <p className="text-sm text-[#9c9c9c] mt-1 mb-6">Real sold comps — the same data resellers use to buy. Now it prices for you.</p>
            {busy && !comps && <div className="h-24 rounded-xl bg-[#141414] animate-pulse" />}
            {comps && (
              <div className="rounded-xl border border-[#2a2a2a] bg-[#111] p-5">
                {comps.median != null ? (
                  <>
                    <div className="flex items-baseline gap-4">
                      <span className="text-3xl font-bold text-emerald-400">${comps.median.toFixed(2)}</span>
                      <span className="text-sm text-[#9c9c9c]">median sold price</span>
                    </div>
                    {comps.p25 != null && comps.p75 != null && (
                      <p className="text-sm text-[#9c9c9c] mt-1">typical range ${comps.p25.toFixed(2)} – ${comps.p75.toFixed(2)} across {comps.count ?? 0} sold listings</p>
                    )}
                    <p className="text-xs text-[#777] mt-2">This data shows publicly on your listing — buyers trust prices they can verify.</p>
                  </>
                ) : (
                  <p className="text-sm text-[#9c9c9c]">Not enough sold data on this one — price it with your hunter instinct.</p>
                )}
              </div>
            )}
            {/* the format choice — the anti-TikTok differentiator, offered at the
                moment the comps are in front of the seller. auctions live in the
                feed for days, not seconds, and every bid carries the oracle. */}
            <div className="mt-5 grid grid-cols-2 gap-3">
              {([
                ["buy_now", "Buy it now", "fixed price — first buyer takes it"],
                ["auction", "Auction", "bids climb for days — the hunt format"],
              ] as const).map(([fmt, name, sub]) => (
                <button key={fmt} type="button" onClick={() => setSaleFormat(fmt)}
                  className={`rounded-xl border p-3.5 text-left transition-colors ${saleFormat === fmt ? "border-emerald-500 bg-emerald-950/30" : "border-[#2a2a2a] bg-[#111] hover:border-[#4a4a4a]"}`}>
                  <p className={`text-sm font-bold ${saleFormat === fmt ? "text-emerald-300" : ""}`}>{name}</p>
                  <p className="text-[11px] text-[#777] mt-1">{sub}</p>
                </button>
              ))}
            </div>

            {saleFormat === "auction" && (
              <div className="mt-4 rounded-xl border border-emerald-500/30 bg-[#0f1413] p-4">
                <p className="text-xs text-emerald-300/90 font-semibold">how it plays: the auction runs in the feed with the comps on screen. bids in the final minutes extend the clock — sniping doesn&apos;t work here. winner gets a checkout link, you get paid like any sale.</p>
                <div className="mt-3 grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs uppercase tracking-wider text-[#777]">starting bid</label>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="text-lg text-[#777]">$</span>
                      <input type="number" step="0.01" min="1" className={inputCls} value={startBid}
                        onChange={(e) => setStartBid(e.target.value)}
                        placeholder={comps?.median ? (comps.median * 0.5).toFixed(2) : "1.00"} />
                    </div>
                    {comps?.median != null && (
                      <button type="button" onClick={() => setStartBid((comps.median! * 0.5).toFixed(2))}
                        className="text-[11px] text-[#8a8a8a] hover:text-emerald-300 mt-1">
                        oracle&apos;s opener: ${(comps.median * 0.5).toFixed(2)} (half of median — starts the room)
                      </button>
                    )}
                  </div>
                  <div>
                    <label className="text-xs uppercase tracking-wider text-[#777]">duration</label>
                    <div className="flex gap-2 mt-1">
                      {[["24", "1d"], ["72", "3d"], ["168", "7d"]].map(([hrs, label]) => (
                        <button key={hrs} type="button" onClick={() => setDurationHours(hrs)}
                          className={`flex-1 rounded-lg border px-2 py-2 text-xs font-bold transition-colors ${durationHours === hrs ? "border-emerald-500 bg-emerald-950/40 text-emerald-300" : "border-[#2a2a2a] text-[#999] hover:border-[#4a4a4a]"}`}>
                          {label}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="mt-5">
              <label className="text-xs uppercase tracking-wider text-[#777]">your price</label>
              <div className="flex items-center gap-2 mt-1">
                <span className="text-2xl text-[#777]">$</span>
                <input type="number" step="0.01" min="1" className={`${inputCls} text-2xl font-bold`} value={price} onChange={(e) => setPrice(e.target.value)} />
              </div>
              {price && parseFloat(price) > 0 && (
                <p className="text-xs text-[#888] mt-2">you keep ${(parseFloat(price) * 0.9).toFixed(2)} after the flat 10% — plus the shipping pass-through</p>
              )}
            </div>
            <button onClick={async () => {
              if (!token || !itemId) return;
              setBusy(true);
              try {
                const patch: Parameters<typeof updateMarketplaceItem>[2] = {
                  price: saleFormat === "auction" ? (parseFloat(startBid) || parseFloat(price)) : parseFloat(price),
                  sale_format: saleFormat,
                };
                if (saleFormat === "auction") {
                  const sb = parseFloat(startBid);
                  if (!sb || sb <= 0) { setError("auctions need a starting bid — try the oracle's opener"); setBusy(false); return; }
                  patch.auction_start_bid = sb;
                  patch.auction_duration_hours = parseInt(durationHours) || 72;
                }
                await updateMarketplaceItem(token, itemId, patch);
                setStep("publish");
              } catch (e) {
                setError(e instanceof Error ? e.message : "could not save price");
              } finally { setBusy(false); }
            }} disabled={!price || parseFloat(price) <= 0 || busy}
              className="mt-6 w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-3.5 disabled:opacity-50">
              review & publish
            </button>
          </div>
        )}

        {step === "publish" && (
          <div>
            <h1 className="text-2xl font-bold">Last look</h1>
            <div className="mt-5 rounded-2xl border border-[#232323] bg-[#111] overflow-hidden">
              {photos[0] && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={marketplacePhotoUrl(photos[0])} alt="" className="w-full aspect-video object-cover" />
              )}
              <div className="p-5">
                {siPolished && (
                  <p className="text-xs text-emerald-400 mb-2">✦ written by SI from your notes — edit anything, it&apos;s your listing</p>
                )}
                <input className="w-full bg-transparent font-bold text-lg focus:outline-none border-b border-transparent focus:border-[#333] pb-1" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
                <textarea className="w-full bg-transparent text-sm text-[#9c9c9c] mt-1 min-h-20 focus:outline-none border-b border-transparent focus:border-[#333] resize-y" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
                <p className="text-2xl font-bold mt-3">${parseFloat(price || "0").toFixed(2)}</p>
                {comps?.median != null && <p className="text-xs text-[#888] mt-1">comps median ${comps.median.toFixed(2)} — shown publicly, on purpose</p>}
              </div>
            </div>
            <div className="mt-4 rounded-xl border border-[#2a2a2a] bg-[#101010] px-4 py-3 text-xs text-[#9c9c9c] leading-relaxed">
              Publishing means: you ship within 2 business days of sale, you honor the 30-day any-reason
              return policy, and the platform takes a flat 10%. That&apos;s the whole deal — no rent, no listing fees, ever.
            </div>
            {/* the drop — tiktok's countdown format, except the hunt is real.
                scheduled drops tease in the feed with a countdown and go
                buyable at zero. first-come, comps on screen. */}
            <div className="mt-4 rounded-xl border border-[#2a2a2a] bg-[#101010] p-4">
              <p className="text-xs font-bold text-[#c9c9c9]">when does it drop?</p>
              <div className="mt-2 grid grid-cols-2 gap-2">
                <button type="button" onClick={() => setDropMode("now")}
                  className={`rounded-lg border px-3 py-2.5 text-xs font-bold text-left transition-colors ${dropMode === "now" ? "border-emerald-500 bg-emerald-950/30 text-emerald-300" : "border-[#2a2a2a] text-[#999] hover:border-[#4a4a4a]"}`}>
                  right now
                  <span className="block text-[10px] font-normal text-[#777] mt-0.5">live in the feed immediately</span>
                </button>
                <button type="button" onClick={() => setDropMode("scheduled")}
                  className={`rounded-lg border px-3 py-2.5 text-xs font-bold text-left transition-colors ${dropMode === "scheduled" ? "border-amber-500 bg-amber-950/30 text-amber-300" : "border-[#2a2a2a] text-[#999] hover:border-[#4a4a4a]"}`}>
                  schedule the drop
                  <span className="block text-[10px] font-normal text-[#777] mt-0.5">countdown in feed — buyable at zero</span>
                </button>
              </div>
              {dropMode === "scheduled" && (
                <div className="mt-3">
                  <input type="datetime-local" value={dropTime} onChange={(e) => setDropTime(e.target.value)}
                    min={new Date(Date.now() + 3600000).toISOString().slice(0, 16)}
                    className="w-full rounded-lg bg-[#141414] border border-[#2a2a2a] px-3 py-2.5 text-sm focus:outline-none focus:border-amber-500 [color-scheme:dark]" />
                  <div className="flex gap-2 mt-2">
                    {[
                      ["tonight 8pm", () => { const d = new Date(); d.setHours(20, 0, 0, 0); if (d.getTime() < Date.now()) d.setDate(d.getDate() + 1); return d; }],
                      ["tomorrow noon", () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(12, 0, 0, 0); return d; }],
                      ["saturday 10am", () => { const d = new Date(); d.setDate(d.getDate() + ((6 - d.getDay() + 7) % 7 || 7)); d.setHours(10, 0, 0, 0); return d; }],
                    ].map(([label, fn]) => (
                      <button key={label as string} type="button"
                        onClick={() => { const d = (fn as () => Date)(); const pad = (n: number) => String(n).padStart(2, "0"); setDropTime(`${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`); }}
                        className="rounded-lg border border-[#2a2a2a] px-2.5 py-1.5 text-[11px] text-[#999] hover:border-amber-500/50 hover:text-amber-300 transition-colors">
                        {label as string}
                      </button>
                    ))}
                  </div>
                  <p className="text-[10px] text-[#777] mt-2">prime hunting hours win — evening drops catch the after-work scroll.</p>
                </div>
              )}
            </div>
            <button onClick={publish} disabled={busy || (dropMode === "scheduled" && !dropTime)}
              className="mt-5 w-full rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-bold py-4 text-lg disabled:opacity-50">
              {busy ? "publishing…" : dropMode === "scheduled" ? "schedule the drop" : "publish to the feed"}
            </button>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
