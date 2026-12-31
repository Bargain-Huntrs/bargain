"use client";

/* The inbox — IG-style thread list on the left/none, simple and fast.
 * v1: list + tap-through to the thread view. */

import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";
import { listDmThreads, type DmThreadSummary } from "@/lib/api";

export default function MessagesClient() {
  const [token, setToken] = useState<string | null>(null);
  const [threads, setThreads] = useState<DmThreadSummary[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/messages";
      return;
    }
    setToken(t);
    listDmThreads(t).then((res) => {
      setThreads(res.threads || []);
      setLoaded(true);
    }).catch(() => setLoaded(true));
  }, []);

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed] flex flex-col">
      <Header />
      <main className="flex-1 w-full max-w-xl mx-auto px-4 py-8">
        <h1 className="text-2xl font-black tracking-tight">messages</h1>
        {!loaded && <div className="mt-6 space-y-2">{[0,1,2].map((i) => <div key={i} className="h-16 rounded-xl bg-[#111] animate-pulse" />)}</div>}
        {loaded && threads.length === 0 && (
          <div className="mt-10 text-center">
            <p className="text-4xl">💬</p>
            <p className="mt-3 text-sm text-[#9c9c9c]">no conversations yet — tap a hunter or a seller and say something. deals start as conversations.</p>
            <Link href="/" className="mt-4 inline-block rounded-full bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400">
              back to the feed
            </Link>
          </div>
        )}
        <div className="mt-4 space-y-1.5">
          {threads.map((t) => (
            <Link key={t.threadId} href={`/messages/${t.threadId}`}
              className="flex items-center gap-3 rounded-xl border border-zinc-800/70 bg-zinc-900/40 px-4 py-3.5 hover:border-emerald-400/40 transition-colors">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-300 font-black text-lg">
                {t.otherName.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <p className={`truncate text-sm font-bold ${t.unread > 0 ? "text-white" : "text-zinc-300"}`}>{t.otherName}</p>
                  {t.at && <span className="shrink-0 text-[10px] text-zinc-500">{new Date(t.at).toLocaleDateString()}</span>}
                </div>
                <p className={`truncate text-xs mt-0.5 ${t.unread > 0 ? "text-zinc-200 font-semibold" : "text-zinc-500"}`}>
                  {t.lastBody || "…"}
                </p>
              </div>
              {t.unread > 0 && (
                <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500 px-1.5 text-[10px] font-black text-black">
                  {t.unread}
                </span>
              )}
            </Link>
          ))}
        </div>
      </main>
      <Footer />
    </div>
  );
}
