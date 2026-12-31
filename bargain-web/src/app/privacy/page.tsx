import type { Metadata } from "next";
import Link from "next/link";
import Header from "@/components/Header";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Privacy Policy – BargainHuntrs",
  description: "How BargainHuntrs collects, uses, and protects your personal information.",
  alternates: { canonical: "/privacy" },
};

const LAST_UPDATED = "December 20, 2026";

export default function PrivacyPage() {
  return (
    <div className="flex flex-col min-h-full bg-white dark:bg-zinc-950">
      <Header />

      <main className="flex-1 px-6 py-16">
        <div className="mx-auto max-w-3xl">
          <h1 className="text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-50">
            Privacy Policy
          </h1>
          <p className="mt-2 text-sm text-zinc-500 dark:text-zinc-500">
            Last updated: {LAST_UPDATED}
          </p>

          <div className="mt-10 space-y-10 text-sm text-zinc-600 dark:text-zinc-400 leading-7">

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">1. Who we are</h2>
              <p>
                BargainHuntrs (&quot;we&quot;, &quot;us&quot;, &quot;our&quot;) is a deal-tracking service operated by
                Reid Family Estates, LLC, doing business as BargainHuntrs. It helps users
                research retail discounts, coupons, and related resale data. You can reach us at{" "}
                <a
                  href="mailto:hello@bargainhuntrs.com"
                  className="font-medium text-zinc-900 dark:text-zinc-50 underline underline-offset-4"
                >
                  hello@bargainhuntrs.com
                </a>
                .
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">2. Information we collect</h2>
              <p className="mb-3">We collect only what we need to provide the service:</p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Account information:</strong>{" "}
                  Your name and email address when you sign up; phone number when you choose to
                  verify one; sign-in/passkey credential metadata; and subscription tier.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Watchlist data:</strong>{" "}
                  Product URLs, target prices, item names, saved deals, alerts, lists, coupon votes
                  and submissions, community posts, referral activity, pool commitments, and
                  seller-application details you add or generate.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Usage data:</strong>{" "}
                  Pages visited, features used, device/browser information, IP address,
                  push-notification tokens when enabled, and actions taken — used to provide and
                  improve the product.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Payment information:</strong>{" "}
                  Processed by our payment provider (Stripe). We never store full card numbers on our servers.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Communications:</strong>{" "}
                  Messages you send us via email or the contact form.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">3. How we use your information</h2>
              <ul className="list-disc pl-5 space-y-2">
                <li>To create and manage your account.</li>
                <li>To provide watchlist monitoring, price alerts, and deal-research features.</li>
                <li>To send you alerts you explicitly opted into (such as email, SMS, push, Discord, or Telegram).</li>
                <li>To process payments, subscriptions, and pool authorization holds.</li>
                <li>To respond to support requests.</li>
                <li>To improve the platform based on aggregate usage patterns.</li>
                <li>To send product updates — you can unsubscribe at any time.</li>
              </ul>
              <p className="mt-3">
                We do <strong className="text-zinc-700 dark:text-zinc-300">not</strong> sell your account,
                contact, or watchlist information for money. Affiliate and advertising partners may receive
                attribution or measurement data as described in the Cookies and tracking section.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">4. SMS / text messaging</h2>
              <p className="mb-3">
                If you opt in to SMS deal alerts, we use your phone number to send you text
                messages about retail deals matching your watch criteria. This section governs
                that program:
              </p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Consent:</strong>{' '}
                  We send text messages only to users who have expressly opted in through their
                  account settings. Consent to receive SMS is never required to create an account,
                  use the platform, or make a purchase.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Message frequency:</strong>{' '}
                  Varies based on deal activity and your alert settings.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Cost:</strong>{' '}
                  Message and data rates may apply. Contact your wireless carrier for details
                  about your text-messaging plan.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Opt-out:</strong>{' '}
                  You can cancel SMS alerts at any time by replying STOP to any message, or by
                  turning off SMS alerts in your account settings. After you reply STOP, you will
                  receive one final confirmation message and no further messages unless you
                  re-subscribe (reply START or re-enable the setting).
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Help:</strong>{' '}
                  Reply HELP to any message for help, or email{' '}
                  <a href="mailto:hello@bargainhuntrs.com" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">hello@bargainhuntrs.com</a>.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Mobile information:</strong>{' '}
                  No mobile information — including your phone number, opt-in status, or messaging
                  data — will be shared with third parties or affiliates for marketing or
                  promotional purposes. Text-messaging opt-in data and consent records are never
                  sold or shared for any purpose other than delivering the messages you requested.
                  We share your number only with our SMS delivery provider (Telnyx) as necessary
                  to transmit those messages.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">5. Cookies and tracking</h2>
              <p className="mb-3">
                We use essential cookies to keep you logged in and maintain your session. In
                addition, the following tracking technologies may run on our site:
              </p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Analytics:</strong>{" "}
                  Google Analytics 4 (gtag.js) may be used to understand aggregate traffic
                  patterns. Google processes this data under its own privacy policy.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Ad measurement:</strong>{" "}
                  We may use cookie-based advertising measurement (such as Google Ads or
                  Microsoft Advertising UET) to measure the effectiveness of our ad campaigns
                  when those tags are enabled.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Affiliate attribution:</strong>{" "}
                  Deal and retailer links on this site are tracked so partner networks (including
                  Impact, Awin, Amazon Associates, and similar programs) can attribute clicks and
                  purchases to BargainHuntrs. These networks may set or read cookies and use
                  tracking scripts to credit commissions. See our{" "}
                  <a href="/disclosure" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">Affiliate Disclosure</a>.
                </li>
              </ul>
              <p className="mt-3">
                You can control cookies through your browser settings; blocking essential cookies
                may prevent login and other core features from working.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">6. Browser extension (BargainHuntrs Lens)</h2>
              <p className="mb-3">
                If you install our optional browser extension and sign in, the extension reads
                product details — item title, listed price, and product identifiers such as UPC,
                GTIN, MPN, or model number — from product pages you actively view on supported
                retail sites (currently walmart.com, target.com, and bestbuy.com) and sends them
                to our API to retrieve the sold-price comparables you request. Analyses you
                choose to save are stored in your account, and your per-product query corrections
                are kept on your device to improve future lookups.
              </p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  The extension runs only on those supported retail sites. It does not read
                  pages on any other sites, does not collect your browsing history, keystrokes,
                  or form entries, and does not send any product data to our servers while you
                  are signed out.
                </li>
                <li>
                  Sign-in tokens are stored locally in your browser (chrome.storage.local) and
                  are never exposed to the retail sites you visit.
                </li>
                <li>
                  Links to eBay shown by the extension include eBay Partner Network affiliate
                  parameters, and we may earn a commission on qualifying purchases — see our{" "}
                  <a href="/disclosure" className="underline hover:text-zinc-900 dark:hover:text-zinc-50">Affiliate Disclosure</a>.
                  Click-attribution data may be shared with that network as described in the
                  Cookies and tracking section.
                </li>
                <li>
                  You can sign out or uninstall the extension at any time; deleting your account
                  removes saved analyses along with your other personal product data.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">7. Marketplace (buying and selling)</h2>
              <p className="mb-3">
                If you buy or sell on the BargainHuntrs marketplace, we collect what the
                transaction requires:
              </p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Buyers:</strong> your email
                  address, shipping address (collected by Stripe at checkout — we never see or
                  store card numbers), order history, tracking events, and any return requests
                  including optional condition photos you submit as evidence. Guest checkout is
                  available; in that case your email is the order identity.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Sellers (partners):</strong>{" "}
                  your application and vetting status, trust tier and order track record, listing
                  content and photos, sales history, payout onboarding information (collected by
                  Stripe Connect, including tax identity details Stripe requires — we do not see
                  your full tax identifiers), and your pickup address if you opt into same-day
                  delivery coverage.
                </li>
                <li>
                  We use this information to fulfill orders, process returns and refunds, pay
                  sellers, enforce the marketplace&apos;s published trust rules, and review disputes —
                  dispute review is done by humans, not solely automated processes.
                </li>
                <li>
                  Order confirmation, shipping, refund, and payout emails are transactional
                  messages required to operate the service; they are not marketing.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">8. Data sharing</h2>
              <p className="mb-3">
                We share your data only with the following categories of service providers, and only
                as necessary to operate the platform:
              </p>
              <ul className="list-disc pl-5 space-y-2">
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Hosting / infrastructure:</strong>{" "}
                  Cloud providers that store our database and serve the application.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Payment processing:</strong>{" "}
                  Stripe processes all payment transactions under their own privacy policy.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Email delivery:</strong>{" "}
                  A transactional email provider to send you alerts and account emails.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Authentication and notifications:</strong>{" "}
                  Firebase/Google may process phone-verification, authentication, and push-notification
                  tokens when those features are used. Telnyx processes SMS delivery and reply keywords
                  (such as STOP or HELP) when SMS deal alerts are used.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">AI processing:</strong>{" "}
                  When you use optional AI assistant or analysis features, the prompts and relevant deal
                  context you submit are processed by our AI service provider to generate a response.
                </li>
                <li>
                  <strong className="text-zinc-700 dark:text-zinc-300">Affiliate networks:</strong>{" "}
                  Click-attribution data is shared with partner networks when you use tracked retailer links.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">9. Data retention</h2>
              <p>
                We retain your account data for as long as your account is active. You can delete
                your account anytime at{" "}
                <Link
                  href="/delete-account"
                  className="font-medium text-zinc-900 dark:text-zinc-50 underline underline-offset-4"
                >
                  bargainhuntrs.com/delete-account
                </Link>
                . If you delete your account, we promptly anonymize your profile and remove personal product data such as watchlists, saved deals, alerts, and lists. Community posts remain attributed to &quot;Deleted user&quot;. We retain only records required for legitimate legal, security, accounting, or billing purposes for the period required.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">10. Your rights</h2>
              <p className="mb-3">You have the right to:</p>
              <ul className="list-disc pl-5 space-y-2">
                <li>Access the personal data we hold about you.</li>
                <li>Request correction of inaccurate data.</li>
                <li>Request deletion of your account and associated data.</li>
                <li>Export your watchlist data in a machine-readable format.</li>
                <li>Opt out of marketing communications at any time.</li>
              </ul>
              <p className="mt-3">
                To exercise any of these rights, email{" "}
                <a
                  href="mailto:hello@bargainhuntrs.com"
                  className="font-medium text-zinc-900 dark:text-zinc-50 underline underline-offset-4"
                >
                  hello@bargainhuntrs.com
                </a>
                .
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">11. Security</h2>
              <p>
                We use HTTPS for connections, bcrypt hashing for passwords, and access controls on
                our infrastructure. No method of transmission over the internet is 100% secure,
                but we take reasonable precautions to protect your information.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">12. Children</h2>
              <p>
                BargainHuntrs is not directed to children under 13. We do not knowingly collect
                personal information from children. If you believe a child has provided us personal
                data, contact us and we will delete it promptly.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">13. Changes to this policy</h2>
              <p>
                We may update this policy from time to time. We&apos;ll notify you of material changes
                via email or an in-app notice at least 7 days before they take effect. Continued use
                of the platform after the effective date constitutes acceptance of the updated policy.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-zinc-900 dark:text-zinc-50 mb-3">14. Contact</h2>
              <p>
                Questions about this policy?{" "}
                <a
                  href="mailto:hello@bargainhuntrs.com"
                  className="font-medium text-zinc-900 dark:text-zinc-50 underline underline-offset-4"
                >
                  hello@bargainhuntrs.com
                </a>
              </p>
            </section>

          </div>

          <div className="mt-12 border-t border-zinc-200 dark:border-zinc-800 pt-6 flex gap-4 text-sm">
            <Link href="/terms" className="font-medium text-zinc-900 dark:text-zinc-50 underline underline-offset-4">
              Terms of Service
            </Link>
            <Link href="/" className="text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-50 transition-colors">
              ← Back to home
            </Link>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
