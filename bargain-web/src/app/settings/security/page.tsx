"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { browserSupportsWebAuthn } from "@simplewebauthn/browser";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import PasskeyButton from "@/components/PasskeyButton";
import { useAuth } from "@/context/AuthContext";

interface RegisteredPasskey {
  credentialId?: string;
  aaguid?: string | null;
  registeredAt: string;
}

function shortCredential(id: string): string {
  if (id.length <= 18) return id;
  return `${id.slice(0, 10)}…${id.slice(-8)}`;
}

function statusPill(ok: boolean, label: string) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold ${
        ok
          ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
          : "bg-amber-100 text-amber-700 dark:bg-amber-950/70 dark:text-amber-300"
      }`}
    >
      <span aria-hidden="true">{ok ? "✓" : "!"}</span>
      {label}
    </span>
  );
}

export default function SecuritySettingsPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [supported, setSupported] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [lastPasskey, setLastPasskey] = useState<RegisteredPasskey | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login?next=/settings/security");
    }
  }, [user, loading, router]);

  useEffect(() => {
    queueMicrotask(() => setSupported(browserSupportsWebAuthn()));
  }, []);

  const emailVerified = user?.emailVerified === true;
  const phoneVerified = user?.phoneVerified === true;

  return (
    <div className="flex min-h-full flex-col bg-zinc-50 dark:bg-zinc-950">
      <Header />

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-12">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Link
              href="/settings"
              className="text-sm font-medium text-zinc-500 transition-colors hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200"
            >
              ← Settings
            </Link>
            <h1 className="mt-2 text-3xl font-black tracking-tight text-zinc-900 dark:text-zinc-50">
              Security & passkeys
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-zinc-600 dark:text-zinc-400">
              Protect your deal alerts, saved haul, referrals, and billing details with phishing-resistant sign-in.
            </p>
          </div>
          <Link
            href="/dashboard"
            className="rounded-xl border border-zinc-300 bg-white px-4 py-2 text-sm font-semibold text-zinc-700 shadow-sm transition-colors hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
          >
            Back to Hunter HQ
          </Link>
        </div>

        <section className="mt-8 overflow-hidden rounded-3xl border border-zinc-200 bg-gradient-to-br from-zinc-950 via-blue-950 to-indigo-950 text-white shadow-xl dark:border-zinc-800">
          <div className="grid gap-8 p-8 lg:grid-cols-[1.35fr_0.65fr]">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.24em] text-blue-300">
                Passkey protection
              </p>
              <h2 className="mt-3 text-2xl font-black tracking-tight sm:text-3xl">
                Register a passkey on this device.
              </h2>
              <p className="mt-3 max-w-xl text-sm leading-6 text-blue-100/80">
                Passkeys use your device unlock — Face ID, Touch ID, Windows Hello, or a security key — so there is no reusable password for a phishing page to steal.
              </p>

              <div className="mt-6 max-w-md">
                {supported === false ? (
                  <div className="rounded-2xl border border-amber-300/30 bg-amber-400/10 p-4 text-sm text-amber-100">
                    This browser does not expose WebAuthn passkeys. Update your browser or use a device with a platform authenticator.
                  </div>
                ) : loading ? (
                  <div className="h-12 animate-pulse rounded-xl bg-white/10" aria-label="Loading passkey controls" />
                ) : user ? (
                  <PasskeyButton
                    mode="register"
                    label="Register a passkey"
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-500 px-5 py-3 text-sm font-bold text-white shadow-lg shadow-blue-950/30 transition-colors hover:bg-blue-400 disabled:opacity-60"
                    onError={(message) => {
                      setError(message);
                      if (message) setSuccess("");
                    }}
                    onSuccess={(result) => {
                      setError("");
                      setSuccess("Passkey registered. This device can now be used for passkey sign-in.");
                      setLastPasskey({
                        credentialId: result?.credential_id,
                        aaguid: result?.aaguid,
                        registeredAt: new Date().toISOString(),
                      });
                    }}
                  />
                ) : (
                  <Link
                    href="/login?next=/settings/security"
                    className="flex w-full items-center justify-center rounded-xl bg-blue-500 px-5 py-3 text-sm font-bold text-white shadow-lg shadow-blue-950/30 transition-colors hover:bg-blue-400"
                  >
                    Sign in to register a passkey
                  </Link>
                )}
              </div>

              {success && (
                <div className="mt-4 rounded-xl border border-emerald-300/30 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-100">
                  {success}
                </div>
              )}
              {error && (
                <div className="mt-4 rounded-xl border border-red-300/30 bg-red-400/10 px-4 py-3 text-sm text-red-100">
                  {error}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-white/10 bg-white/[0.07] p-5 backdrop-blur">
              <h3 className="text-sm font-bold uppercase tracking-wide text-blue-200">
                How it works
              </h3>
              <ol className="mt-4 space-y-3 text-sm text-blue-100/80">
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-400/20 text-xs font-bold text-blue-200">1</span>
                  We request a one-time registration challenge from BargainHuntrs.
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-400/20 text-xs font-bold text-blue-200">2</span>
                  Your device verifies you locally and creates a cryptographic key pair.
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-400/20 text-xs font-bold text-blue-200">3</span>
                  Only the public key is stored — never your biometric or device PIN.
                </li>
              </ol>
            </div>
          </div>
        </section>

        <div className="mt-8 grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
          <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">Account protection status</h2>
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
              Verification signals that make account recovery and trusted alerts safer.
            </p>
            <div className="mt-5 space-y-4">
              <div className="flex items-center justify-between gap-4 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-950/60">
                <div>
                  <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">Email</p>
                  <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">{user?.email || "Your sign-in email"}</p>
                </div>
                {statusPill(emailVerified, emailVerified ? "Verified" : "Check inbox")}
              </div>
              <div className="flex items-center justify-between gap-4 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-950/60">
                <div>
                  <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">Mobile number</p>
                  <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                    {user?.phoneNumber || "Verify from Hunter HQ to enable trusted SMS alerts"}
                  </p>
                </div>
                {statusPill(phoneVerified, phoneVerified ? "Verified" : "Not verified")}
              </div>
            </div>
          </section>

          <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-50">This device</h2>
                <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
                  Registration confirmation for the passkey created in this browser session.
                </p>
              </div>
              <span className="rounded-full bg-blue-100 px-3 py-1 text-xs font-bold text-blue-700 dark:bg-blue-950/70 dark:text-blue-300">
                WebAuthn
              </span>
            </div>

            {lastPasskey ? (
              <div className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 dark:border-emerald-900 dark:bg-emerald-950/30">
                <div className="flex items-start gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-lg text-white">✓</span>
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-emerald-900 dark:text-emerald-300">Passkey active</p>
                    <p className="mt-1 break-all font-mono text-xs text-emerald-700 dark:text-emerald-400">
                      {lastPasskey.credentialId ? shortCredential(lastPasskey.credentialId) : "credential registered"}
                    </p>
                    <p className="mt-1 text-xs text-emerald-700/80 dark:text-emerald-400/80">
                      Registered {new Date(lastPasskey.registeredAt).toLocaleString()}
                    </p>
                  </div>
                </div>
              </div>
            ) : (
              <div className="mt-5 rounded-xl border border-dashed border-zinc-300 bg-zinc-50 p-5 dark:border-zinc-700 dark:bg-zinc-950/50">
                <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
                  No passkey has been registered from this browser session yet.
                </p>
                <p className="mt-1 text-xs leading-5 text-zinc-500 dark:text-zinc-400">
                  Use the registration control above. You can register each device you use for faster sign-in.
                </p>
              </div>
            )}

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <Link
                href="/forgot-password"
                className="rounded-xl border border-zinc-200 px-4 py-3 text-sm font-semibold text-zinc-700 transition-colors hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-800"
              >
                Reset password →
              </Link>
              <Link
                href="/settings/notifications"
                className="rounded-xl border border-zinc-200 px-4 py-3 text-sm font-semibold text-zinc-700 transition-colors hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-800"
              >
                Alert security notifications →
              </Link>
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
