import type { Metadata } from "next";
import ReturnsConsoleClient from "./ReturnsConsoleClient";

export const metadata: Metadata = {
  title: "Returns review — bargainhuntrs admin",
};

export default function AdminReturnsPage() {
  return <ReturnsConsoleClient />;
}
