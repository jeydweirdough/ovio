import { PageHeader } from "@/src/kit/ui/sheet";
import { can } from "@/src/modules/crm/lib/access";
import { getCompanyMe, load } from "@/src/kit/lib/api";
import type { SalesRules } from "@/src/kit/lib/types";
import { NoAccess } from "@/src/modules/crm/components/admin/words";
import { RulesEditor } from "@/src/modules/crm/components/catalogue/rules-editor";

export const metadata = { title: "Pricing and retention" };

export default async function PricingPage() {
  const me = await getCompanyMe();
  if (!can(me, "products.view")) return <NoAccess what="products" />;
  const rules = await load<SalesRules>("/pricing");
  return (
    <>
      <PageHeader title="Settings">The rules every quote is priced by, and when a quiet customer counts as at risk or lost.</PageHeader>
      <RulesEditor rules={rules} />
    </>
  );
}
