import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import AgreementAccept from "./AgreementAccept";

export const metadata: Metadata = {
  title: "Partner Seller Agreement — BargainHuntrs",
  description: "The agreement between BargainHuntrs and its marketplace selling partners.",
  robots: { index: false },
};

const EFFECTIVE = "December 31, 2026";

export default function SellerAgreementPage() {
  return (
    <div className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
      <Header />
      <main className="max-w-3xl mx-auto px-4 py-12">
        <h1 className="text-3xl font-bold">Partner Seller Agreement</h1>
        <p className="text-sm text-[#888] mt-2">Version v1 · Effective {EFFECTIVE}</p>

        <div className="mt-8 space-y-8 text-sm text-[#c9c9c9] leading-7">
          <section>
            <h2 className="text-lg font-bold text-white mb-2">1. The relationship</h2>
            <p>BargainHuntrs (&ldquo;the platform&rdquo;) operates a feed-first marketplace. You (&ldquo;partner&rdquo;) own your inventory, set your final price, and ship your items. The platform provides demand distribution, listing tools, pricing intelligence, payment processing, and buyer service. Partners are independent sellers — not employees, agents, franchisees, or joint venturers of the platform.</p>
            <p className="mt-2">The platform does not compete with partners: the platform sells no inventory of its own on the marketplace and never will.</p>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">2. Listings and content</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li>Every listing must show <strong>real photographs of the actual item</strong> — minimum one, standard four. Stock photography alone is prohibited for one-of-one items.</li>
              <li>Condition must be described honestly using the platform&apos;s condition ladder (new / like new / good / fair / for parts). Secondhand condition is disclosed in the first sentence of every description.</li>
              <li>Platform SI tools may draft listing copy from seller input; the seller reviews and owns final content. The platform may correct factual category or condition errors with notice.</li>
              <li>Prohibited items include: weapons, drugs, supplements and ingestibles, medical devices, children&apos;s products subject to mandatory federal certification, recalled items, counterfeits, items the seller may not legally sell, and anything requiring licensing the seller does not hold.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">3. Pricing intelligence</h2>
            <p>The platform provides sold-comparables pricing data at listing time. It is advisory market data, not an appraisal, valuation, or guarantee of sale price. Sellers set final prices. The platform displays pricing-context data publicly as part of its transparency design.</p>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">4. Fees</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li><strong>Commission: 10% flat</strong> of the item sale price, charged only when an item sells. The rate in effect at the moment of listing is snapshotted onto the listing and applies to that sale — rate changes never retroactively affect live listings.</li>
              <li>No listing fees. No monthly fees. No payment-processing surcharges to sellers.</li>
              <li>Optional flat-fee &ldquo;boost&rdquo; promotion may be offered; boosts are always labeled Sponsored to buyers and never affect organic ranking beyond their stated weight.</li>
              <li>Shipping is charged to buyers at a flat published rate and passes through the platform&apos;s economics as described in the payout section.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">5. Fulfillment</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li>Partners must dispatch sold items within <strong>2 business days</strong> of order confirmation, with tracking.</li>
              <li>Repeated or unexcused dispatch breaches affect trust standing and may lead to suspension under Section 8.</li>
              <li>Partners ship using their own materials and carrier accounts unless the platform provides labels.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">6. Returns and refunds</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li><strong>All sales carry a mandatory 30-day return window</strong> for buyers. This is a platform-wide trust commitment and a condition of selling.</li>
              <li>For items under $25, refunds may be issued without requiring physical return at the platform&apos;s discretion.</li>
              <li>Returns above $25 may require physical return or human review per the platform&apos;s returns engine.</li>
              <li>Refund costs are allocated per fault: item-not-as-described and condition disputes are the seller&apos;s responsibility — including return shipping. Buyer&apos;s-remorse returns within the window are shared platform risk while the trust model matures.</li>
              <li>Fraudulent-return abuse is investigated; partners receive actual review by a human before any debit, and may present evidence.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">7. Payment and payouts</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li>Buyer payments are processed by the platform via Stripe. Funds are held until delivery confirmation plus a short dispute window, then paid out to the partner&apos;s Stripe Connect account. <strong>Payouts are never made from platform funds in advance of sale proceeds.</strong></li>
              <li>New partners begin on a probation trust tier: a limited number of live listings (currently 5). The limit relaxes automatically at a published proven-order threshold (currently 15) — no application, no review, no human bottleneck.</li>
              <li>Partners must complete Stripe Connect onboarding, including tax identity information. The platform reports earnings as required by law (1099-K/1099-NEC as applicable).</li>
              <li>Sales tax on marketplace sales is collected and remitted by the platform where marketplace-facilitator laws apply.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">8. Enforcement — fix before strike</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li>Policy issues are handled humanely and transparently: the partner is told <strong>what happened and what corrects it</strong>, in writing, with reasonable time to fix it. Suspension always includes the reason and the path back. There are no silent algorithmic terminations.</li>
              <li>Immediate suspension without a correction window is reserved for illegal items, fraud, or safety issues.</li>
              <li>Partners may reply to any enforcement notice and reach a human.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">9. Liability and intellectual property</h2>
            <ul className="list-disc pl-5 space-y-1.5">
              <li>Partners warrant they own or may legally sell listed items, and that listings do not infringe third-party rights. Partners are responsible for their items&apos; safety and legality.</li>
              <li>The platform&apos;s liability is limited to the commission actually retained on the transaction(s) giving rise to the claim, to the maximum extent permitted by law.</li>
              <li>Partners grant the platform a license to display listing content for sale and marketing of the marketplace.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-bold text-white mb-2">10. Term and termination</h2>
            <p>Either side may end the relationship at any time. Open orders are completed or refunded. Sections on liability, payment of amounts owed, and dispute resolution survive.</p>
          </section>
        </div>

        <AgreementAccept />
      </main>
      <Footer />
    </div>
  );
}
