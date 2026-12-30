import type { Metadata } from "next";
import NewListingClient from "./NewListingClient";

export const metadata: Metadata = { title: "List a find — BargainHuntrs" };

export default function NewListingPage() {
  return <NewListingClient />;
}
