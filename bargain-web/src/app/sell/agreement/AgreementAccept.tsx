"use client";

import { useEffect, useState } from "react";
import { authService } from "@/lib/authService";
import { acceptSellerAgreement, getPartnerStatus } from "@/lib/api";

/* the clickthrough — one recorded consent, versioned. publishing any listing
 * gates on the current version server-side, so this button is the paper
 * trail the whole seller relationship stands on. */
export default function AgreementAccept() {
  const [state, setState] = useState<"loading" | "anon" | "ready" | "accepted" | "working">("loading");
  const [version, setVersion] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    const token = authService.getToken();
    if (!token) { setState("anon"); return; }
    getPartnerStatus(token)
      .then((s) => {
        if (s.agreementVersion === "v1-2026-12-31") { setState("accepted"); setVersion(s.agreementVersion); }
        else setState("ready");
      })
      .catch(() => setState("ready"));
  }, []);

  async function accept() {
    const token = authService.getToken();
    if (!token) { setState("anon"); return; }
    setState("working");
    try {
      const r = await acceptSellerAgreement(token);
      setVersion(r.version);
      setState("accepted");
    } catch (e) {
      setNote(e instanceof Error ? e.message : "acceptance failed — try again");
      setState("ready");
    }
  }

  return (
    <div className="mt-12 rounded-2xl border border-emerald-900/50 bg-emerald-950/20 p-6">
      {state === "accepted" && (
        <p className="text-sm text-emerald-300 font-semibold">Accepted — {version}. You can publish listings.</p>
      )}
      {state === "ready" && (
        <>
          <p className="text-sm text-[#c9c9c9]">Read it? One click records your acceptance — timestamped and versioned. Publishing any listing requires it.</p>
          <button onClick={accept}
            className="mt-4 rounded-xl bg-emerald-500 px-6 py-3 text-sm font-bold text-black hover:bg-emerald-400">
            I accept the Partner Seller Agreement
          </button>
        </>
      )}
      {state === "working" && <p className="text-sm text-[#888]">recording…</p>}
      {state === "anon" && (
        <p className="text-sm text-[#c9c9c9]">
          <a href="/login?next=/sell/agreement" className="text-emerald-400 font-semibold hover:underline">Log in</a> to accept the agreement and start selling.
        </p>
      )}
      {state === "loading" && <p className="text-sm text-[#666]">…</p>}
      {note && <p className="text-xs text-red-400 mt-2">{note}</p>}
    </div>
  );
}
