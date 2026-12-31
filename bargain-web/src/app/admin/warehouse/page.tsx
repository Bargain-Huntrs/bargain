import type { Metadata } from "next";
import WarehouseOpsClient from "./WarehouseOpsClient";

export const metadata: Metadata = {
  title: "Warehouse ops — bargainhuntrs admin",
};

export default function WarehouseOpsPage() {
  return <WarehouseOpsClient />;
}
