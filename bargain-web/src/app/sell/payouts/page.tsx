import type { Metadata } from "next";
import PayoutsReturnClient from "./PayoutsReturnClient";

export const metadata: Metadata = { title: "Payout setup — BargainHuntrs" };

export default function PayoutsPage() {
  return <PayoutsReturnClient />;
}
