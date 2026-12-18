// Shared pricing plan data used by both the server-rendered pricing page
// (comparison table / FAQ) and the client-side plan cards (Stripe checkout).
//
// `planId` maps each frontend plan to a backend subscription plan id
// ("free" | "hunter") used by the /subscriptions/create-checkout-session
// endpoint. The actual Stripe price is configured via env vars on the backend.

export interface PlanFeature {
  label: string;
  value: string;
}

export interface Plan {
  name: string;
  planId: "free" | "hunter" | "pro" | "agency";
  price: string;
  period: string;
  tagline: string;
  description: string;
  cta: string;
  href: string;
  highlight: boolean;
  badge: string | null;
  features: PlanFeature[];
}

export const plans: Plan[] = [
  {
    name: "Free",
    planId: "free",
    price: "$0",
    period: "forever",
    tagline: "Start finding deals today.",
    description:
      "No credit card. Browse the public deal feed, get email alerts, and track prices before you buy.",
    cta: "Start free",
    href: "/signup",
    highlight: false,
    badge: null,
    features: [
      { label: "Browse all deals", value: "✓" },
      { label: "Coupon codes", value: "✓" },
      { label: "Email alerts", value: "✓" },
      { label: "Watchlist items", value: "10" },
      { label: "Price history", value: "✓" },
      { label: "Early extreme-drop access", value: "—" },
      { label: "Support", value: "Community" },
    ],
  },
  {
    name: "Hunter",
    planId: "hunter",
    price: "$9.99",
    period: "/ month",
    tagline: "Get deep drops earlier.",
    description:
      "Early extreme-drop access and unlimited watchlist items before free members.",
    cta: "Go Hunter",
    href: "/signup",
    highlight: true,
    badge: "Best value",
    features: [
      { label: "Browse all deals", value: "✓" },
      { label: "Coupon codes", value: "✓" },
      { label: "Email alerts", value: "✓" },
      { label: "Early extreme-drop access", value: "✓" },
      { label: "Watchlist items", value: "Unlimited" },
      { label: "Price history", value: "✓" },
      { label: "Support", value: "Email" },
    ],
  },
];
