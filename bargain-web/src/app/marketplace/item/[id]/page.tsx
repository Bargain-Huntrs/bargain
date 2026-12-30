import type { Metadata } from "next";
import ItemPageClient from "./ItemPageClient";

export const metadata: Metadata = {
  title: "Item — BargainHuntrs Marketplace",
};

export const revalidate = 300;

export default async function ItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ItemPageClient id={id} />;
}
