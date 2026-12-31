import type { Metadata } from "next";
import ThreadClient from "./ThreadClient";

export const metadata: Metadata = {
  title: "Conversation | BargainHuntrs",
};

export default function ThreadPage() {
  return <ThreadClient />;
}
