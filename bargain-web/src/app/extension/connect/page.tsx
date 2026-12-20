"use client";

/**
 * Extension connect page — the pairing half of the Lens auth flow.
 *
 * The extension cannot exercise passkeys at a chrome-extension:// origin,
 * so connection happens here on the real web origin: the extension opens
 * this page with the pairing token in the URL fragment (#pt=… — fragments
 * never hit the network or server logs), the user signs in with their
 * normal password/passkey, and this page registers only the token with the
 * API. Credentials are then claimed by the extension polling /pair/claim —
 * tokens are never rendered into this page.
 */
import { useEffect, useState } from "react";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.bargainhuntrs.com";
const TOKEN_KEY = "bargain_auth_token";

type State =
  | { phase: "checking" }
  | { phase: "no-token" }
  | { phase: "need-login" }
  | { phase: "ready"; token: string }
  | { phase: "registering" }
  | { phase: "done" }
  | { phase: "error"; message: string };

export default function ExtensionConnectPage() {
  const [state, setState] = useState<State>({ phase: "checking" });

  useEffect(() => {
    const hash = window.location.hash;
    const m = hash.match(/pt=([0-9a-f]{32,128})/i);
    if (!m) {
      setState({ phase: "no-token" });
      return;
    }
    const pairingToken = m[1];
    const accessToken = localStorage.getItem(TOKEN_KEY);
    if (!accessToken) {
      // send them through the normal login, then right back here (hash survives
      // because we stash it — query strings don't carry fragments across redirects)
      sessionStorage.setItem("lens_pairing_token", pairingToken);
      setState({ phase: "need-login" });
      return;
    }
    setState({ phase: "ready", token: pairingToken });
  }, []);

  useEffect(() => {
    if (state.phase !== "ready") return;
    void register(state.token);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.phase]);

  async function register(pairingToken: string) {
    setState({ phase: "registering" });
    const accessToken = localStorage.getItem(TOKEN_KEY);
    try {
      const resp = await fetch(`${API_URL}/api/v1/auth/extension/pair`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ pairing_token: pairingToken, device_label: "Browser extension" }),
      });
      if (resp.status === 401) {
        sessionStorage.setItem("lens_pairing_token", pairingToken);
        setState({ phase: "need-login" });
        return;
      }
      if (!resp.ok) {
        setState({ phase: "error", message: `Connect failed (${resp.status}) — try again from the extension.` });
        return;
      }
      setState({ phase: "done" });
    } catch {
      setState({ phase: "error", message: "Network error — check your connection and retry from the extension." });
    }
  }

  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />
      <main className="flex flex-1 flex-col items-center justify-center px-4 py-16">
        <div className="w-full max-w-md rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-900 text-center">
          <div className="mx-auto mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-amber-500 to-amber-700 text-xl font-black text-zinc-950">
            ◆
          </div>
          <h1 className="mb-2 text-xl font-bold text-zinc-900 dark:text-zinc-50">Connect BargainHuntrs Lens</h1>

          {state.phase === "checking" || state.phase === "registering" ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">Connecting your extension…</p>
          ) : null}

          {state.phase === "no-token" ? (
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              This page is opened by the BargainHuntrs Lens extension during connect. If you landed here directly,
              open the extension popup and choose <strong>Connect account</strong>.
            </p>
          ) : null}

          {state.phase === "need-login" ? (
            <>
              <p className="mb-5 text-sm text-zinc-500 dark:text-zinc-400">
                Sign in with your normal BargainHuntrs account — passkeys work here. You&apos;ll come right back to
                finish connecting.
              </p>
              <Link
                href="/login?next=/extension/connect/resume"
                className="inline-block rounded-lg bg-gradient-to-br from-amber-600 to-amber-500 px-5 py-2.5 text-sm font-bold text-zinc-950 hover:brightness-110"
              >
                Sign in to connect
              </Link>
              <p className="mt-4 text-xs text-zinc-500 dark:text-zinc-400">
                No account yet?{" "}
                <Link
                  href="/signup?next=/extension/connect/resume"
                  className="font-semibold text-zinc-700 underline underline-offset-4 hover:text-zinc-900 dark:text-zinc-300 dark:hover:text-zinc-50"
                >
                  Create one free
                </Link>{" "}
                — email and password is all it takes, and the free tier includes 25 fresh comp lookups a month.
              </p>
            </>
          ) : null}

          {state.phase === "done" ? (
            <>
              <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-500">
                ✓
              </div>
              <p className="text-sm text-zinc-600 dark:text-zinc-300">
                Extension connected. You can close this tab — the panel on retailer pages is active now.
              </p>
            </>
          ) : null}

          {state.phase === "error" ? (
            <p className="text-sm text-red-500">{state.message}</p>
          ) : null}

          <p className="mt-6 text-[11px] leading-relaxed text-zinc-400 dark:text-zinc-500">
            Your password and passkeys never touch the extension. The extension receives a limited-scope,
            revocable session — disconnect it anytime from the extension popup or your account.
          </p>
        </div>
      </main>
      <Footer />
    </div>
  );
}
