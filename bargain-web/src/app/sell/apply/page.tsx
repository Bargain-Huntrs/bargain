import type { Metadata } from "next";
import ApplyClient from "./ApplyClient";

export const metadata: Metadata = {
  title: "Become a partner seller — BargainHuntrs",
  description:
    "The first seller cohort is hand-picked. Apply in one click — approval is human, the caps relax themselves as your track record grows.",
};

export default function ApplyPage() {
  return <ApplyClient />;
}
