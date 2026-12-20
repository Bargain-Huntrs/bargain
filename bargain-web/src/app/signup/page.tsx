"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { authService } from "@/lib/authService";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import PasskeyButton from "@/components/PasskeyButton";
import PhoneVerify from "@/components/PhoneVerify";
import PasswordInput from "@/components/auth/PasswordInput";
import { trackSignUp } from "@/lib/ads";
import { watchDeal, watchStore } from "@/lib/api";

type SignupIntentContext = {
  intent: string | null;
  retailer: string | null;
  store: string | null;
  retailerKey: string | null;
  watchDealId: string | null;
};

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function cleanContextText(value: string | null, maxLength = 80): string | null {
  if (!value) return null;
  const cleaned = value.replace(/[\u0000-\u001f\u007f]/g, "").trim().slice(0, maxLength);
  return cleaned || null;
}

export default function SignupPage() {
  const router = useRouter();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [phoneToken, setPhoneToken] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [registered, setRegistered] = useState(false);
  const [referralCode, setReferralCode] = useState("");
  const [signupContext, setSignupContext] = useState<SignupIntentContext>({
    intent: null,
    retailer: null,
    store: null,
    retailerKey: null,
    watchDealId: null,
  });
  const [watchAdded, setWatchAdded] = useState(false);
  const [watchAddFailed, setWatchAddFailed] = useState(false);
  // Optional post-signup destination (e.g. the extension connect flow hands
  // users back to /extension/connect/resume). Same open-redirect validation
  // as the login page: local absolute paths only.
  const [nextPath, setNextPath] = useState("/dashboard");

  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      const params = new URLSearchParams(window.location.search);
      const next = params.get("next") || params.get("redirect");
      if (next && next.startsWith("/") && !next.startsWith("//")) {
        setNextPath(next);
      }
      const ref = cleanContextText(params.get("ref"), 120);
      if (ref) {
        setReferralCode(ref);
      }
      const watchDealId = cleanContextText(params.get("watchDeal"), 64);
      setSignupContext({
        intent: cleanContextText(params.get("intent"), 40),
        retailer: cleanContextText(params.get("retailer"), 80),
        store: cleanContextText(params.get("store"), 100),
        retailerKey: cleanContextText(params.get("retailerKey"), 100),
        watchDealId: watchDealId && UUID_RE.test(watchDealId) ? watchDealId : null,
      });
    });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setErrorStatus(null);
    setLoading(true);
    if (phone.trim() && !phoneToken) {
      setError("Verify your phone with the one-time SMS code, or clear the phone field.");
      setLoading(false);
      return;
    }
    const result = await authService.register({
      email, password, referralCode,
      firstName, lastName,
      phoneNumber: phone,
      phoneProof: phoneToken ?? undefined,
    });
    if (result.success) {
      trackSignUp("password");
      setWatchAdded(false);
      setWatchAddFailed(false);
      // The visitor arrived here by pressing a deal's Watch button as a
      // guest. Complete that intent with the fresh session instead of
      // dropping them back at the top of the funnel. Failure never blocks or
      // rolls back account creation — they can still watch the deal manually.
      if (signupContext.watchDealId && result.accessToken) {
        try {
          await watchDeal(result.accessToken, signupContext.watchDealId);
          setWatchAdded(true);
        } catch {
          setWatchAddFailed(true);
        }
      } else if (
        signupContext.intent === "store-alerts" &&
        result.accessToken &&
        (signupContext.retailerKey || signupContext.store)
      ) {
        // Store-page guests asked for retailer-level alerts. Complete that
        // exact intent with the fresh session — no fake "feature coming soon"
        // dead end and no extra manual step after registration.
        try {
          await watchStore(
            result.accessToken,
            signupContext.retailerKey || signupContext.store || ""
          );
          setWatchAdded(true);
        } catch {
          setWatchAddFailed(true);
        }
      }
      setRegistered(true);
    } else {
      setError(result.error || "Signup failed");
      setErrorStatus(result.status ?? null);
    }
    setLoading(false);
  }

  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />

      <main className="flex flex-1 flex-col items-center justify-center px-4 py-16">
        <div className="w-full max-w-md">
          {/* Logo mark */}
          <div className="mb-8 text-center">
            <Link href="/" className="inline-flex items-center gap-2 group">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/icons/icon-fox-192.png" alt="BargainHuntrs" width={36} height={36} className="h-9 w-9" />
            </Link>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            {/* Auth mode toggle */}
            <div className="mb-6 grid grid-cols-2 gap-1 rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800">
              <Link
                href={nextPath === "/dashboard" ? "/login" : `/login?next=${encodeURIComponent(nextPath)}`}
                className="rounded-lg px-3 py-2 text-center text-sm font-medium text-zinc-600 transition-colors hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100"
              >
                Sign in
              </Link>
              <span className="rounded-lg bg-white px-3 py-2 text-center text-sm font-semibold text-zinc-900 shadow-sm dark:bg-zinc-900 dark:text-zinc-50">
                Get started
              </span>
            </div>
            <div className="mb-6">
              <h1 className="text-2xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50">
                Create your account
              </h1>
              <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                Start tracking retail discounts and price drops today
              </p>
            </div>

            {signupContext.intent === "price-drop" && signupContext.watchDealId && (
              <div className="mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-blue-900/60 dark:bg-blue-950/30 dark:text-blue-200">
                <p className="font-semibold">Price-drop alert setup</p>
                <p className="mt-1 leading-5">
                  Create your free account and we&apos;ll add the deal watch you
                  requested automatically.
                </p>
                {registered && watchAdded && (
                  <p className="mt-2 font-medium text-emerald-700 dark:text-emerald-300">
                    ✓ Deal watch added — price-drop alerts are on.
                  </p>
                )}
                {registered && watchAddFailed && (
                  <p className="mt-2 font-medium text-amber-700 dark:text-amber-300">
                    Account created. Reopen the deal and tap Watch once more to
                    finish enabling alerts.
                  </p>
                )}
              </div>
            )}

            {signupContext.intent === "store-alerts" && signupContext.retailer && (
              <div className="mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-blue-900/60 dark:bg-blue-950/30 dark:text-blue-200">
                <p className="font-semibold">{signupContext.retailer} deal-alert setup</p>
                <p className="mt-1 leading-5">
                  Create your free account and we&apos;ll automatically watch{" "}
                  {signupContext.retailer} for newly ingested deals. Matches arrive
                  in a digest — never one email per deal.
                </p>
                {registered && watchAdded && (
                  <p className="mt-2 font-medium text-emerald-700 dark:text-emerald-300">
                    ✓ Store watch added — new-deal alerts are on.
                  </p>
                )}
                {registered && watchAddFailed && (
                  <p className="mt-2 font-medium text-amber-700 dark:text-amber-300">
                    Account created. Return to the {signupContext.retailer} page and
                    tap Watch once more to finish enabling alerts.
                  </p>
                )}
              </div>
            )}

            {error && (
              <div className="mb-5 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600 dark:bg-red-950/40 dark:text-red-400">
                {error}
                {errorStatus === 409 && (
                  <span className="ml-1">
                    <Link href={nextPath === "/dashboard" ? "/login" : `/login?next=${encodeURIComponent(nextPath)}`} className="underline font-medium">
                      Log in instead
                    </Link>
                  </span>
                )}
              </div>
            )}

            <form className="space-y-5" onSubmit={handleSubmit} suppressHydrationWarning>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="firstName"
                    className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                  >
                    First name <span className="text-zinc-400 font-normal">(optional)</span>
                  </label>
                  <input
                    id="firstName"
                    type="text"
                    autoComplete="given-name"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-4 py-3 text-base text-zinc-900 placeholder-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-600"
                  />
                </div>
                <div>
                  <label
                    htmlFor="lastName"
                    className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                  >
                    Last name <span className="text-zinc-400 font-normal">(optional)</span>
                  </label>
                  <input
                    id="lastName"
                    type="text"
                    autoComplete="family-name"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 px-4 py-3 text-base text-zinc-900 placeholder-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-600"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="phone"
                  className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                >
                  Mobile number <span className="text-zinc-400">(optional, SMS-verified)</span>
                </label>
                <input
                  id="phone"
                  type="tel"
                  autoComplete="tel"
                  placeholder="(555) 123-4567"
                  value={phone}
                  onChange={(e) => { setPhone(e.target.value); setPhoneToken(null); }}
                  className="w-full rounded-xl border border-zinc-300 px-4 py-3 text-base text-zinc-900 placeholder-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-600"
                />
                {phoneToken ? (
                  <p className="mt-1.5 text-xs text-emerald-600 dark:text-emerald-400">✓ Phone verified via SMS</p>
                ) : (
                  phone && (
                    <div className="mt-2 rounded-xl border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-700 dark:bg-zinc-800/50">
                      <PhoneVerify
                        phone={phone}
                        compact
                        onVerified={setPhoneToken}
                      />
                    </div>
                  )
                )}
                <p className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-600">
                  Optional — US numbers work without +1. Numbers are saved only after SMS verification and are used for SMS deal alerts.
                </p>
              </div>

              <div>
                <label
                  htmlFor="email"
                  className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                >
                  Email address
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-4 py-3 text-base text-zinc-900 placeholder-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-600"
                />
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5"
                >
                  Password
                </label>
                <PasswordInput
                  id="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-4 py-3 text-base text-zinc-900 placeholder-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-1 focus:ring-zinc-500 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-50 dark:placeholder-zinc-600"
                />
                <p className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-600">
                  8+ characters with upper & lowercase letters and a number.
                </p>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-zinc-900 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-50 dark:text-zinc-900 dark:hover:bg-zinc-200 shadow-sm"
              >
                {loading ? "Creating account…" : "Create account"}
              </button>
              <p className="text-center text-xs text-zinc-400 dark:text-zinc-600">
                We&apos;ll email you a verification link after signup.
              </p>
            </form>

            {/* Passkey option — only available after the account is created. */}
            {registered ? (
              <div className="mt-6">
                <div className="relative mb-4">
                  <div className="absolute inset-0 flex items-center">
                    <span className="w-full border-t border-zinc-200 dark:border-zinc-800" />
                  </div>
                  <div className="relative flex justify-center text-xs">
                    <span className="bg-white px-2 text-zinc-500 dark:bg-zinc-900 dark:text-zinc-400">
                      Secure your account
                    </span>
                  </div>
                </div>
                <PasskeyButton
                  mode="register"
                  label="Add a passkey for faster sign-in"
                  onError={setError}
                  onSuccess={() => router.push(nextPath)}
                />
                <button
                  type="button"
                  onClick={() => router.push(nextPath)}
                  className="mt-3 w-full text-center text-xs font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-50"
                >
                  Skip for now
                </button>
              </div>
            ) : (
              <div className="mt-6">
                <div className="relative mb-4">
                  <div className="absolute inset-0 flex items-center">
                    <span className="w-full border-t border-zinc-200 dark:border-zinc-800" />
                  </div>
                  <div className="relative flex justify-center text-xs">
                    <span className="bg-white px-2 text-zinc-500 dark:bg-zinc-900 dark:text-zinc-400">
                      or
                    </span>
                  </div>
                </div>
                <PasskeyButton
                  mode="login"
                  email={email}
                  label="Sign in with a passkey"
                  onError={setError}
                  onSuccess={() => router.push(nextPath)}
                />
                {!email && (
                  <p className="mt-2 text-center text-xs text-zinc-400 dark:text-zinc-600">
                    Already have a passkey? Enter your email to sign in.
                  </p>
                )}
              </div>
            )}

            <p className="mt-6 text-center text-sm text-zinc-500 dark:text-zinc-400">
              Already have an account?{" "}
              <Link
                href={nextPath === "/dashboard" ? "/login" : `/login?next=${encodeURIComponent(nextPath)}`}
                className="font-semibold text-zinc-900 hover:underline dark:text-zinc-50"
              >
                Sign in
              </Link>
            </p>
          </div>

          <p className="mt-6 text-center text-xs text-zinc-400 dark:text-zinc-600">
            By signing up you agree to our{" "}
            <Link href="/terms" className="underline underline-offset-4 hover:text-zinc-900 dark:hover:text-zinc-50">
              Terms
            </Link>{" "}
            and{" "}
            <Link href="/privacy" className="underline underline-offset-4 hover:text-zinc-900 dark:hover:text-zinc-50">
              Privacy Policy
            </Link>
            .
          </p>
        </div>
      </main>

      <Footer />
    </div>
  );
}
