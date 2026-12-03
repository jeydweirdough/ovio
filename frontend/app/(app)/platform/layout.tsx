import type { ReactNode } from "react";
import { AdminConsoleFrame } from "@/src/ovio/admin-console/frame";

export default function AdminConsoleLayout({ children }: { children: ReactNode }) {
  return <AdminConsoleFrame>{children}</AdminConsoleFrame>;
}
