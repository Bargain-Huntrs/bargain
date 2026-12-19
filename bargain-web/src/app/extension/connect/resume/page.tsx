"use client";

/**
 * Post-login resume hop — the pairing fragment can't survive the login
 * redirect (fragments don't travel in `next` query params), so the connect
 * page stashes the token in sessionStorage and this page re-register it.
 */
import { useEffect, useState } from "react";
import Header from "@/components/Header";
import Footer from "@/components/Footer";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.bargainhuntrs.com";
const TOKEN_KEY = "bargain_auth_token";

export default function ExtensionConnectResumePage() {
  const [message, setMessage] = useState("Finishing connection…");
  const [done, setDone] = useState(false);

  useEffect(() => {
    const pairingToken = sessionStorage.getItem("lens_pairing_token");
    const accessToken = localStorage.getItem(TOKEN_KEY);
    if (!pairingToken) {
      setMessage("Nothing to resume — start connect from the extension popup.");
      return;
    }
    if (!accessToken) {
      setMessage("You're signed out — sign in and try again.");
      return;
    }
    void (async () => {
      try {
        const resp = await fetch(`${API_URL}/api/v1/auth/extension/pair`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({ pairing_token: pairingToken, device_label: "Browser extension" }),
        });
        if (resp.ok) {
          sessionStorage.removeItem("lens_pairing_token");
          setDone(true);
          setMessage("Extension connected. You can close this tab — the panel on retailer pages is active now.");
        } else {
          setMessage(`Connect failed (${resp.status}) — retry from the extension popup.`);
        }
      } catch {
        setMessage("Network error — retry from the extension popup.");
      }
    })();
  }, []);

  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />
      <main className="flex flex-1 flex-col items-center justify-center px-4 py-16">
        <div className="w-full max-w-md rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-900 text-center">
          <div className="mx-auto mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-amber-500 to-amber-700 text-xl font-black text-zinc-950">
            ◆
          </div>
          <h1 className="mb-2 text-xl font-bold text-zinc-900 dark:text-zinc-50">Connect BargainHuntrs Lens</h1>
          {done ? (
            <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-500">
              ✓
            </div>
          ) : null}
          <p className="text-sm text-zinc-600 dark:text-zinc-300">{message}</p>
        </div>
      </main>
      <Footer />
    </div>
  );
}
