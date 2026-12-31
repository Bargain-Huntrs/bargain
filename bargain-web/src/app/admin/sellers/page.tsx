import type { Metadata } from "next";
import SellersConsoleClient from "./SellersConsoleClient";

export const metadata: Metadata = {
  title: "Sellers — bargainhuntrs admin",
};

export default function AdminSellersPage() {
  return <SellersConsoleClient />;
}
