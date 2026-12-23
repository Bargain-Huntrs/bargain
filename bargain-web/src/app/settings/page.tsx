import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";

const SETTINGS_CARDS = [
  {
    href: "/settings/profile",
    eyebrow: "Identity",
    title: "Profile",
    description: "Your name, public nickname, referral code, and account details.",
    accent: "border-zinc-200 bg-zinc-100 text-zinc-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300",
    icon: "ID",
  },
  {
    href: "/settings/security",
    eyebrow: "Account protection",
    title: "Security & passkeys",
    description: "Register a device passkey, review sign-in protection, and reach recovery tools.",
    accent: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-900 dark:bg-blue-950/40 dark:text-blue-300",
    icon: "SEC",
  },
  {
    href: "/settings/notifications",
    eyebrow: "Deal delivery",
    title: "Notifications",
    description: "Control push, email, SMS, niche subscriptions, alert caps, and quiet hours.",
    accent: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300",
    icon: "MSG",
  },
  {
    href: "/billing",
    eyebrow: "Membership",
    title: "Billing",
    description: "Review your plan, renewal state, and subscription management options.",
    accent: "border-violet-200 bg-violet-50 text-violet-700 dark:border-violet-900 dark:bg-violet-950/40 dark:text-violet-300",
    icon: "PAY",
  },
  {
    href: "/delete-account",
    eyebrow: "Privacy",
    title: "Data & deletion",
    description: "Understand what is stored and use the self-service account deletion flow.",
    accent: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300",
    icon: "DATA",
  },
];

export default function SettingsPage() {
  return (
    <div className="flex min-h-full flex-col bg-zinc-50 dark:bg-zinc-950">
      <Header />

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-12">
        <div className="overflow-hidden rounded-3xl border border-zinc-200 bg-gradient-to-br from-zinc-950 via-blue-950 to-indigo-950 p-8 text-white shadow-xl dark:border-zinc-800">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div className="max-w-2xl">
              <p className="text-xs font-bold uppercase tracking-[0.24em] text-blue-300">
                Account settings
              </p>
              <h1 className="mt-3 text-3xl font-black tracking-tight sm:text-4xl">
                Tune the hunter command center.
              </h1>
              <p className="mt-3 text-sm leading-6 text-blue-100/80">
                Security, delivery preferences, billing, and privacy controls — organized in one place so account upkeep never becomes a scavenger hunt.
              </p>
            </div>
            <Link
              href="/dashboard"
              className="rounded-xl border border-white/20 bg-white/10 px-4 py-2 text-sm font-semibold text-white backdrop-blur transition-colors hover:bg-white/15"
            >
              Back to Hunter HQ
            </Link>
          </div>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {SETTINGS_CARDS.map((card) => (
            <Link
              key={card.href}
              href={card.href}
              className="group rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-bold ${card.accent}`}>
                    <span aria-hidden="true">{card.icon}</span>
                    {card.eyebrow}
                  </span>
                  <h2 className="mt-4 text-xl font-bold text-zinc-900 dark:text-zinc-50">
                    {card.title}
                  </h2>
                  <p className="mt-2 text-sm leading-6 text-zinc-600 dark:text-zinc-400">
                    {card.description}
                  </p>
                </div>
                <span className="text-2xl font-semibold text-zinc-300 transition-transform group-hover:translate-x-1 group-hover:text-zinc-500 dark:text-zinc-700 dark:group-hover:text-zinc-400">
                  →
                </span>
              </div>
            </Link>
          ))}
        </div>
      </main>

      <Footer />
    </div>
  );
}
