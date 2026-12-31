"use client";

/* The hunter profile — IG/TikTok grammar: identity + proof + grid of finds.
 * Sellers never build a store, but the person IS the trust surface. */

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { getHunterProfile, startDmThread, marketplacePhotoUrl, type HunterProfile } from "@/lib/api";

export default function HunterProfileClient() {
  const params = useParams();
  const id = String(params?.id || "");
  const [profile, setProfile] = useState<HunterProfile | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!id) return;
    getHunterProfile(id).then(setProfile).catch(() => setMissing(true));
  }, [id]);

  function message() {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/hunters/" + id;
      return;
    }
    const first = window.prompt(`say something to ${profile?.name || "this hunter"}:`);
    if (!first || !first.trim()) return;
    startDmThread(t, id, first.trim()).then((res) => {
      window.location.href = "/messages/" + res.threadId;
    }).catch(() => {});
  }

  const rep = profile?.reputation;

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed] flex flex-col">
      <Header />
      <main className="flex-1 w-full max-w-2xl mx-auto px-4 py-10">
        {missing && (
          <div className="text-center py-20">
            <p className="text-lg font-bold">hunter not found</p>
            <Link href="/" className="mt-3 inline-block text-sm text-emerald-400">back to the feed →</Link>
          </div>
        )}
        {!profile && !missing && <div className="h-40 rounded-2xl bg-[#111] animate-pulse" />}
        {profile && (
          <>
            {/* identity row — the IG shape */}
            <div className="flex items-center gap-5">
              <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 border border-emerald-500/30 text-3xl font-black text-emerald-300 shadow-[0_0_30px_rgba(16,185,129,0.2)]">
                {profile.name.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <h1 className="truncate text-2xl font-black tracking-tight">{profile.name}</h1>
                <p className="text-xs text-zinc-500 mt-0.5">
                  {profile.tier === "trusted" ? "trusted hunter" : "hunter"}
                  {profile.memberSince ? ` · since ${new Date(profile.memberSince).toLocaleDateString([], { month: "short", year: "numeric" })}` : ""}
                </p>
                <div className="mt-2 flex items-center gap-4 text-sm">
                  <span><strong className="text-white">{rep?.orders ?? 0}</strong> <span className="text-zinc-500">sold</span></span>
                  <span>
                    <strong className="text-white">{rep?.ratingAvg != null ? `${rep.ratingAvg}★` : "—"}</strong>
                    <span className="text-zinc-500"> {rep?.ratingCount ? `(${rep.ratingCount} ratings)` : "no ratings yet"}</span>
                  </span>
                  {rep?.shipOnTimeRate != null && (
                    <span><strong className="text-white">{Math.round(rep.shipOnTimeRate * 100)}%</strong> <span className="text-zinc-500">on-time</span></span>
                  )}
                </div>
              </div>
              <button onClick={message}
                className="shrink-0 rounded-full bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400 shadow-[0_0_20px_rgba(16,185,129,0.35)]">
                message
              </button>
            </div>

            {/* the finds grid — TikTok/IG profile grammar exactly */}
            <p className="mt-8 mb-3 text-xs uppercase tracking-[0.25em] text-zinc-500">live finds — {profile.finds.length}</p>
            {profile.finds.length === 0 ? (
              <p className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-6 text-center text-sm text-zinc-500">
                nothing live right now — the good ones go fast
              </p>
            ) : (
              <div className="grid grid-cols-3 gap-1.5">
                {profile.finds.map((f) => (
                  <Link key={f.id} href={`/marketplace/item/${f.id}`}
                    className="group relative aspect-square overflow-hidden rounded-lg border border-zinc-800/60 bg-zinc-900">
                    {f.photos[0] ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={marketplacePhotoUrl(f.photos[0])} alt={f.title}
                        className="h-full w-full object-cover transition-transform group-hover:scale-105" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-zinc-700 text-xs">no photo</div>
                    )}
                    <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 to-transparent px-2 pb-1.5 pt-6">
                      <p className="truncate text-[11px] font-bold text-white">{f.price != null ? `$${f.price.toFixed(2)}` : ""}</p>
                      {f.quantity === 1 && <p className="text-[9px] text-red-300/90">1 only</p>}
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}
