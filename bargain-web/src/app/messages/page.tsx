import type { Metadata } from "next";
import MessagesClient from "./MessagesClient";

export const metadata: Metadata = {
  title: "Messages | BargainHuntrs",
  description: "Your conversations with hunters, sellers and buyers.",
};

export default function MessagesPage() {
  return <MessagesClient />;
}
