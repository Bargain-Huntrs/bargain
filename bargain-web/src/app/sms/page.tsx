import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";

export const dynamic = "force-static";

export const metadata: Metadata = {
  title: "SMS Deal Alerts Program | BargainHuntrs",
  description:
    "How BargainHuntrs SMS deal alerts work: opt-in consent, message frequency, costs, and how to opt out with STOP.",
  alternates: { canonical: "/sms" },
  robots: { index: true },
};

export default function SmsProgramPage() {
  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6 lg:px-8">
        <h1 className="text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50 sm:text-4xl">
          SMS Deal Alerts Program
        </h1>
        <p className="mt-4 text-sm text-zinc-500 dark:text-zinc-400">
          Last updated: December 2026
        </p>

        <section className="mt-8 space-y-8 text-zinc-700 dark:text-zinc-300 leading-relaxed">
          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
              What the program is
            </h2>
            <p className="mt-3">
              BargainHuntrs — operated by Reid Family Estates, LLC — offers optional
              SMS deal alerts. When a product you are tracking drops in price or a
              matching retail discount is detected, we send a text message to the
              phone number you verified. Messages contain the product name, current
              price, and a link to the deal page on bargainhuntrs.com.
            </p>
          </div>

          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
              How you opt in
            </h2>
            <p className="mt-3">
              SMS alerts are opt-in only, and off by default for every account. The
              sign-up flow is:
            </p>
            <ol className="mt-3 list-decimal pl-6 space-y-2">
              <li>Create a BargainHuntrs account at bargainhuntrs.com.</li>
              <li>Verify your phone number with a one-time passcode in account settings.</li>
              <li>
                Enable the &quot;SMS deal alerts&quot; toggle in your notification settings.
                The toggle is available only to paid subscribers and cannot be enabled
                by accident — it is never pre-checked.
              </li>
            </ol>
            <p className="mt-3">
              By enabling SMS deal alerts, you agree to receive recurring informational
              and marketing text messages from BargainHuntrs at the phone number you
              verified. Message frequency varies with deal activity and your alert
              settings. Message and data rates may apply. Reply STOP to opt out at any
              time, HELP for help. We will not share your mobile information with third
              parties or affiliates for marketing or promotional purposes.
            </p>
            <p className="mt-3">
              Consent to receive SMS messages is not a condition of purchasing any
              goods or services, and is never required to create an account.
            </p>
          </div>

          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
              How to opt out
            </h2>
            <ul className="mt-3 list-disc pl-6 space-y-2">
              <li>
                Reply <strong>STOP</strong> to any message — your alerts are disabled
                automatically and you receive one final confirmation message.
              </li>
              <li>
                Or turn off the SMS deal alerts toggle in your{" "}
                <a href="/settings/notifications" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">
                  notification settings
                </a>.
              </li>
              <li>
                To rejoin later, reply <strong>START</strong> or re-enable the toggle.
              </li>
            </ul>
          </div>

          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
              Cost, frequency, carriers
            </h2>
            <ul className="mt-3 list-disc pl-6 space-y-2">
              <li>Message frequency varies with deal activity and your settings.</li>
              <li>Message and data rates may apply; contact your carrier for plan details.</li>
              <li>Carriers are not liable for delayed or undelivered messages.</li>
            </ul>
          </div>

          <div>
            <h2 className="text-xl font-semibold text-zinc-900 dark:text-zinc-50">
              Help
            </h2>
            <p className="mt-3">
              Reply <strong>HELP</strong> to any message, or email{" "}
              <a href="mailto:hello@bargainhuntrs.com" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">
                hello@bargainhuntrs.com
              </a>
              . See our{" "}
              <a href="/privacy" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">Privacy Policy</a>{" "}
              and{" "}
              <a href="/terms" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">Terms of Service</a>{" "}
              for the full program terms.
            </p>
          </div>
        </section>
      </main>
      <Footer />
    </div>
  );
}
