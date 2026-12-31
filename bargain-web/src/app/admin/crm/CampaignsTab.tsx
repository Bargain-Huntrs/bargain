"use client";

import { useCallback, useEffect, useState } from "react";
import {
  crmListCampaigns, crmCreateCampaign, crmCampaignDetail, crmAudienceCount, crmSendCampaign,
  type CrmCampaign,
} from "@/lib/api";

/* outreach — the CRM was a read-only ledger before this. segment the
 * membership, write once, send through the branded mail machinery with a
 * per-recipient ledger. compliance footer (unsubscribe + postal) is
 * hardwired server-side — no campaign ships without it. */
export default function CampaignsTab({ idToken }: { idToken: string | null }) {
  const [campaigns, setCampaigns] = useState<CrmCampaign[]>([]);
  const [detail, setDetail] = useState<CrmCampaign | null>(null);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [tier, setTier] = useState("");
  const [sellersOnly, setSellersOnly] = useState(false);
  const [buyersOnly, setBuyersOnly] = useState(false);
  const [audienceCount, setAudienceCount] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!idToken) return;
    crmListCampaigns(idToken).then(setCampaigns).catch((e) => setError(e.message));
  }, [idToken]);
  useEffect(load, [load]);

  function audienceFilter() {
    const f: Record<string, unknown> = { verifiedOnly: true };
    if (tier) f.tier = tier;
    if (sellersOnly) f.sellersOnly = true;
    if (buyersOnly) f.buyersOnly = true;
    return f;
  }

  useEffect(() => {
    if (!idToken || !creating) return;
    const t = setTimeout(() => {
      crmAudienceCount(idToken, audienceFilter()).then(setAudienceCount).catch(() => setAudienceCount(null));
    }, 400);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tier, sellersOnly, buyersOnly, creating, idToken]);

  async function create() {
    if (!idToken) return;
    setBusy(true); setError(null);
    try {
      await crmCreateCampaign(idToken, { name: name.trim(), subject: subject.trim(), body_text: body, audience: audienceFilter() });
      setNotice("draft saved — review it, then hit send.");
      setCreating(false); setName(""); setSubject(""); setBody("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "create failed");
    } finally { setBusy(false); }
  }

  async function openDetail(id: string) {
    if (!idToken) return;
    try {
      setDetail(await crmCampaignDetail(idToken, id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "load failed");
    }
  }

  async function send(id: string, count: number) {
    if (!idToken) return;
    if (!window.confirm(`Send to ${count} members? This is real email — it cannot be unsent.`)) return;
    setBusy(true); setError(null);
    try {
      const r = await crmSendCampaign(idToken, id);
      setNotice(`sent: ${r.sent} delivered, ${r.failed} failed.`);
      setDetail(null);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "send failed");
    } finally { setBusy(false); }
  }

  const inputCls = "w-full rounded-lg bg-zinc-900 border border-zinc-700 px-3 py-2 text-sm text-zinc-100 focus:outline-none focus:border-emerald-500";

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-zinc-100">outreach campaigns</h2>
        <button onClick={() => setCreating((c) => !c)}
          className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-bold text-black hover:bg-emerald-400">
          {creating ? "cancel" : "+ new campaign"}
        </button>
      </div>
      {notice && <p className="text-sm text-emerald-400">{notice}</p>}
      {error && <p className="text-sm text-red-400">{error}</p>}

      {creating && (
        <div className="rounded-xl border border-zinc-700 bg-zinc-900/60 p-4 space-y-3">
          <input className={inputCls} placeholder="campaign name — internal, e.g. 'january seller recruitment'" value={name} onChange={(e) => setName(e.target.value)} />
          <input className={inputCls} placeholder="subject line — honest, never clickbait (CAN-SPAM)" value={subject} onChange={(e) => setSubject(e.target.value)} />
          <textarea className={`${inputCls} min-h-40`} placeholder="the email — plain text, paragraphs become the body. the branded shell, unsubscribe link and postal footer wrap it automatically."
            value={body} onChange={(e) => setBody(e.target.value)} />
          <div className="flex flex-wrap items-center gap-4 text-sm text-zinc-300">
            <span className="text-xs uppercase tracking-wider text-zinc-500">audience</span>
            <select className="rounded-lg bg-zinc-900 border border-zinc-700 px-2 py-1.5 text-sm" value={tier} onChange={(e) => setTier(e.target.value)}>
              <option value="">all tiers</option>
              <option value="free">free</option>
              <option value="hunter">hunter</option>
            </select>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={sellersOnly} onChange={(e) => setSellersOnly(e.target.checked)} /> sellers only</label>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={buyersOnly} onChange={(e) => setBuyersOnly(e.target.checked)} /> buyers only</label>
            <span className="text-emerald-400 font-bold">{audienceCount == null ? "…" : `${audienceCount} recipients`}</span>
          </div>
          <button onClick={create} disabled={busy || name.trim().length < 3 || subject.trim().length < 3 || body.trim().length < 10 || !audienceCount}
            className="rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-bold text-black hover:bg-emerald-400 disabled:opacity-40">
            save draft
          </button>
        </div>
      )}

      {detail && (
        <div className="rounded-xl border border-zinc-700 bg-zinc-900/60 p-4 space-y-3">
          <div className="flex items-start justify-between">
            <div>
              <p className="font-bold text-zinc-100">{detail.name}</p>
              <p className="text-sm text-zinc-400">subject: {detail.subject}</p>
            </div>
            <button onClick={() => setDetail(null)} className="text-zinc-500 hover:text-zinc-300">×</button>
          </div>
          <pre className="whitespace-pre-wrap rounded-lg bg-zinc-950 border border-zinc-800 p-3 text-xs text-zinc-300 max-h-48 overflow-y-auto">{detail.bodyText}</pre>
          {detail.status === "draft" && (
            <button onClick={() => send(detail.id, detail.recipientCount || 0)} disabled={busy}
              className="rounded-lg bg-red-500 px-5 py-2 text-sm font-bold text-white hover:bg-red-400 disabled:opacity-40">
              {busy ? "sending…" : "send it — real email, no undo"}
            </button>
          )}
          {detail.sends && detail.sends.length > 0 && (
            <div className="max-h-40 overflow-y-auto text-xs">
              {detail.sends.map((s, i) => (
                <div key={i} className="flex justify-between border-b border-zinc-800 py-1">
                  <span className="text-zinc-400">{s.email}</span>
                  <span className={s.status === "sent" ? "text-emerald-400" : "text-red-400"}>{s.status}{s.error ? ` — ${s.error}` : ""}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="space-y-2">
        {campaigns.length === 0 && <p className="text-sm text-zinc-500">no campaigns yet — the membership is sitting there unmailed.</p>}
        {campaigns.map((c) => (
          <button key={c.id} onClick={() => openDetail(c.id)}
            className="w-full text-left rounded-xl border border-zinc-800 bg-zinc-900/40 px-4 py-3 hover:border-zinc-600 transition">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-zinc-100">{c.name}</p>
              <span className={`text-xs font-bold uppercase ${c.status === "sent" ? "text-emerald-400" : c.status === "draft" ? "text-zinc-400" : "text-amber-400"}`}>{c.status}</span>
            </div>
            <p className="text-xs text-zinc-500 mt-0.5">{c.subject}</p>
            {c.status === "sent" && (
              <p className="text-xs text-zinc-500 mt-1">{c.sentCount} sent · {c.failedCount} failed · {c.sentAt ? new Date(c.sentAt).toLocaleDateString() : ""}</p>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
