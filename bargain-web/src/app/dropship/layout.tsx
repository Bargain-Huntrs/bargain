import type { Metadata } from "next";

// Dropship pools board — the page redirects anonymous visitors to /login, so
// it has no public content to index. Kept noindex; title helps browser UX.
export const metadata: Metadata = {
  title: "Dropship Pools — Supplier Deal-Sheet Review",
  description:
    "Review group-buy deal-sheet structure and demand signals. Purchasing is disabled pending supplier, fulfillment, tax, and legal review.",
  robots: { index: false, follow: false },
};

export default function DropshipLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
