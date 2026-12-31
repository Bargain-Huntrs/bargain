"use client";

/* One conversation — chat bubbles, composer pinned at the bottom,
 * polling refresh (websockets are machinery v1 doesn't need). */

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Header from "@/components/Header";
import { authService } from "@/lib/authService";
import { readDmThread, sendDmMessage, type DmMessage } from "@/lib/api";

export default function ThreadClient() {
  const params = useParams();
  const threadId = String(params?.threadId || "");
  const [token, setToken] = useState<string | null>(null);
  const [messages, setMessages] = useState<DmMessage[]>([]);
  const [itemId, setItemId] = useState<string | null>(null);
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const load = useCallback((t: string) => {
    readDmThread(t, threadId).then((res) => {
      setMessages(res.messages || []);
      setItemId(res.itemId);
    }).catch(() => {});
  }, [threadId]);

  useEffect(() => {
    const t = authService.getToken?.() || localStorage.getItem("bargain_auth_token");
    if (!t) {
      window.location.href = "/login?next=/messages";
      return;
    }
    setToken(t);
    load(t);
    const timer = setInterval(() => { if (!document.hidden) load(t); }, 8000);
    return () => clearInterval(timer);
  }, [threadId, load]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  async function send() {
    if (!token || !body.trim() || busy) return;
    setBusy(true);
    const text = body.trim();
    setBody("");
    try {
      await sendDmMessage(token, threadId, text);
      load(token);
    } catch {
      setBody(text); // never lose the words
    } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed] flex flex-col">
      <Header />
      <main className="flex-1 w-full max-w-xl mx-auto px-4 py-6 flex flex-col">
        <Link href="/messages" className="text-xs text-zinc-500 hover:text-emerald-300">← all messages</Link>
        {itemId && (
          <Link href={`/marketplace/item/${itemId}`} className="mt-2 rounded-xl border border-zinc-800 bg-zinc-900/50 px-3 py-2 text-xs text-emerald-300/90 hover:border-emerald-400/40">
            about a marketplace find — view the listing →
          </Link>
        )}
        <div className="mt-4 flex-1 space-y-2.5">
          {messages.length === 0 && <div className="h-16 rounded-xl bg-[#111] animate-pulse" />}
          {messages.map((m) => (
            <div key={m.id} className={`flex ${m.mine ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                m.mine
                  ? "bg-emerald-500 text-black rounded-br-md"
                  : "bg-zinc-800 text-zinc-100 rounded-bl-md"
              }`}>
                {m.body}
                <span className={`block mt-1 text-[9px] ${m.mine ? "text-black/50" : "text-zinc-500"}`}>
                  {m.at ? new Date(m.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : ""}
                  {m.mine && m.read ? " · read" : ""}
                </span>
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
        <div className="sticky bottom-0 mt-4 flex items-center gap-2 border-t border-zinc-800/80 bg-[#0a0a0a] py-3">
          <input value={body} onChange={(e) => setBody(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") send(); }}
            placeholder="say something…" maxLength={2000}
            className="flex-1 rounded-full bg-zinc-900 border border-zinc-700/60 px-4 py-3 text-sm focus:outline-none focus:border-emerald-500" />
          <button onClick={send} disabled={busy || !body.trim()}
            className="rounded-full bg-emerald-500 px-5 py-3 text-sm font-bold text-black disabled:opacity-40 hover:bg-emerald-400">
            send
          </button>
        </div>
      </main>
    </div>
  );
}
