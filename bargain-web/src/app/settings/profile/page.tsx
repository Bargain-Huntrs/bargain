"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { authService } from "@/lib/authService";

export default function ProfileSettingsPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<any>(null);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [nickname, setNickname] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      const r = await authService.getProfile();
      if (!r.success || !r.user) {
        router.replace("/login?next=/settings/profile");
        return;
      }
      setUser(r.user);
      setFirstName(r.user.firstName || "");
      setLastName(r.user.lastName || "");
      setNickname(r.user.nickname || "");
      setLoading(false);
    })();
  }, [router]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaved(false);
    setError("");
    const r = await authService.updateProfile({
      firstName: firstName.trim(),
      lastName: lastName.trim(),
      nickname: nickname.trim(),
    });
    setSaving(false);
    if (r.success) {
      setSaved(true);
      setUser({ ...user, firstName: firstName.trim(), lastName: lastName.trim(), nickname: nickname.trim() });
      setTimeout(() => setSaved(false), 3000);
    } else {
      setError(r.error || "Couldn't save — try again");
    }
  };

  const memberSince = (() => {
    const raw = user?.createdAt;
    if (!raw) return null;
    const d = new Date(raw);
    if (Number.isNaN(d.getTime())) return null;
    return d.toLocaleDateString(undefined, { month: "long", year: "numeric" });
  })();

  return (
    <div className="flex min-h-full flex-col bg-zinc-50 dark:bg-zinc-950">
      <Header />
      <main className="mx-auto w-full max-w-3xl flex-1 px-6 py-12">
        <Link href="/settings" className="text-xs font-medium text-zinc-500 hover:text-zinc-700 dark:text-zinc-400 dark:hover:text-zinc-200">
          ← All settings
        </Link>
        <h1 className="mt-2 text-2xl font-black tracking-tight text-zinc-900 dark:text-zinc-50">Profile</h1>
        <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
          Who you are across the hunt. Your nickname is the only thing other members ever see.
        </p>

        {loading ? (
          <p className="mt-10 text-sm text-zinc-500">Loading…</p>
        ) : (
          <div className="mt-8 space-y-6">
            {/* Identity — editable */}
            <form onSubmit={save} className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">Your name</h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="firstName" className="text-xs font-medium text-zinc-500 dark:text-zinc-400">First name</label>
                  <input
                    id="firstName"
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 focus:border-blue-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-50"
                  />
                </div>
                <div>
                  <label htmlFor="lastName" className="text-xs font-medium text-zinc-500 dark:text-zinc-400">Last name</label>
                  <input
                    id="lastName"
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 focus:border-blue-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-50"
                  />
                </div>
              </div>
              <div className="mt-4">
                <label htmlFor="nickname" className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                  Public nickname
                </label>
                <input
                  id="nickname"
                  value={nickname}
                  onChange={(e) => setNickname(e.target.value)}
                  placeholder="Shown on the leaderboard and community — never your real name"
                  className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 placeholder-zinc-400 focus:border-blue-500 focus:outline-none dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-50"
                />
                <p className="mt-1.5 text-[11px] text-zinc-400 dark:text-zinc-500">
                  This is what other hunters see on the leaderboard, community threads, and deals you post. Leave blank and your email prefix shows instead.
                </p>
              </div>
              {error && <p className="mt-3 text-xs text-red-600 dark:text-red-400">{error}</p>}
              <div className="mt-4 flex items-center gap-3">
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-50 dark:text-zinc-900 dark:hover:bg-zinc-200"
                >
                  {saving ? "Saving…" : "Save changes"}
                </button>
                {saved && <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400">✓ Saved</span>}
              </div>
            </form>

            {/* Account facts — read-only */}
            <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
              <h2 className="text-sm font-semibold text-zinc-900 dark:text-zinc-50">Account</h2>
              <dl className="mt-4 divide-y divide-zinc-100 dark:divide-zinc-800">
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-xs text-zinc-500 dark:text-zinc-400">Email</dt>
                  <dd className="text-sm font-medium text-zinc-900 dark:text-zinc-50">{user?.email}</dd>
                </div>
                {user?.phoneNumber && (
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="text-xs text-zinc-500 dark:text-zinc-400">Phone</dt>
                    <dd className="text-sm font-medium text-zinc-900 dark:text-zinc-50">{user.phoneNumber}</dd>
                  </div>
                )}
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-xs text-zinc-500 dark:text-zinc-400">Plan</dt>
                  <dd className="text-sm font-medium uppercase text-zinc-900 dark:text-zinc-50">
                    {user?.subscriptionTier || user?.subscription_tier || "free"}
                  </dd>
                </div>
                {memberSince && (
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="text-xs text-zinc-500 dark:text-zinc-400">Member since</dt>
                    <dd className="text-sm font-medium text-zinc-900 dark:text-zinc-50">{memberSince}</dd>
                  </div>
                )}
                {user?.referralCode && (
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="text-xs text-zinc-500 dark:text-zinc-400">Your referral code</dt>
                    <dd className="font-mono text-sm font-semibold text-zinc-900 dark:text-zinc-50">{user.referralCode}</dd>
                  </div>
                )}
              </dl>
              <p className="mt-3 text-[11px] leading-relaxed text-zinc-400 dark:text-zinc-500">
                Email and phone changes come through their verification flows — hit your dashboard banner or security settings. Password reset lives in{" "}
                <Link href="/settings/security" className="text-blue-600 hover:underline dark:text-blue-400">Security</Link>.
              </p>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
