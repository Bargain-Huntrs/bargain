import type { Metadata } from "next";
import SellerDashboardClient from "./SellerDashboardClient";

export const metadata: Metadata = { title: "Your listings — BargainHuntrs" };

export default function SellerListingsPage() {
  return <SellerDashboardClient />;
}
