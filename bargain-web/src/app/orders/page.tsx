import type { Metadata } from "next";
import OrdersClient from "./OrdersClient";

export const metadata: Metadata = {
  title: "Your orders — bargainhuntrs",
  description: "Every purchase, every status, one place.",
};

export default function OrdersPage() {
  return <OrdersClient />;
}
