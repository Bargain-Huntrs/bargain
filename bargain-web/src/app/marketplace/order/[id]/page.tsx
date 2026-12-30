import type { Metadata } from "next";
import OrderPageClient from "./OrderPageClient";

export const metadata: Metadata = { title: "Your order — BargainHuntrs" };

export default async function OrderPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <OrderPageClient id={id} />;
}
