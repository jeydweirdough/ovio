import type { ReactNode } from "react";
import { AdminConsoleFrame } from "@/src/ovio/admin-console/frame";
import { getAccount } from "@/src/kit/lib/account";
import { Empty, Sheet } from "@/src/kit/ui/sheet";

// Ovio Operations (2026-10-30): every company, accounts and operators, services and their
// connections, and troubleshooting, for Ovio's operators only. A company's own settings are in
// its Admin Console (/platform), never here.
export default async function OperationsLayout({ children }: { children: ReactNode }) {
  const me = await getAccount();
  return (
    <AdminConsoleFrame console="operations">
      {me.staff ? (
        children
      ) : (
        <Sheet>
          <Empty icon="apps" title="For Ovio's operators">
            Companies, services and troubleshooting are kept by Ovio&apos;s operators. Your company&apos;s settings are in the Admin Console.
          </Empty>
        </Sheet>
      )}
    </AdminConsoleFrame>
  );
}
