import { load } from "@/src/modules/inventory/lib/api";
import { NoAccess } from "@/src/modules/inventory/components/ui";
import { BomButton, OrderAtTable, PayTable } from "@/src/modules/inventory/components/making";
import { context, type Search } from "@/src/modules/inventory/lib/page";
import type { Register } from "@/src/modules/inventory/lib/pos-types";
import { FormButton, StepButton } from "@/src/kit/simple/parts";
import { Empty, PageHeader, SectionTitle, Sheet } from "@/src/kit/ui/sheet";
import { ToggleLinks } from "@/src/kit/ui/toggle-links";

// Making things (2026-12-04, owner: finish Manufacturing and Food and beverage): bills of materials and production,
// recipes, and a restaurant's tables and kitchen.

type Bom = { id: string; kind: string; makes: number; product: { id: string; name: string; sku: string; unit: string }; lines: { componentId: string; name: string; quantity: number; unit: string }[]; costPerBatch: number };
type MO = { id: string; number: string; status: string; quantity: number; product: { name: string }; warehouse: { name: string }; costCentavos: number; createdBy: string; doneAt: string | null };
type Item = { id: string; name: string; sku: string; sellingPrice?: number };
const one = (v: string | string[] | undefined) => (typeof v === "string" ? v : "");

async function itemsOf() {
  const rows = await load<Item[] | { items: Item[] }>("/inventory/products?status=active&limit=500");
  return (Array.isArray(rows) ? rows : rows.items).map((i) => ({ id: i.id, name: i.name, sku: i.sku, priceCentavos: i.sellingPrice ?? 0 }));
}

export async function ProductionPage({ searchParams }: { searchParams: Search }) {
  const { fmt, may, at } = await context();
  if (!may("production.view")) return <NoAccess what="production" />;
  const kind = one((await searchParams).kind) === "recipe" ? "recipe" : "production";
  const [boms, orders, items, wh] = await Promise.all([
    load<{ items: Bom[] }>(`/inventory/boms?kind=${kind}`),
    kind === "production" ? load<{ items: MO[] }>("/inventory/production-orders?status=all").catch(() => ({ items: [] })) : Promise.resolve({ items: [] as MO[] }),
    itemsOf(),
    load<{ stores: { id: string; name: string }[] }>("/inventory/pos").catch(() => ({ stores: [] as { id: string; name: string }[] })),
  ]);
  return (
    <>
      <PageHeader title={kind === "recipe" ? "Recipes" : "Production"} actions={may("production.edit") && <BomButton items={items} kind={kind} />}
        tools={<ToggleLinks current={kind} options={[{ value: "production", label: "Bills of materials", href: "/inventory/production" }, { value: "recipe", label: "Recipes", href: "/inventory/production?kind=recipe" }]} />}>
        {kind === "recipe" ? "What each dish uses. Selling the dish takes its ingredients out of stock." : "What goes into each item, and production orders: components out, the finished item in at their cost."}
      </PageHeader>
      <Sheet className="mb-5">
        {boms.items.length === 0 ? <Empty icon="lists" title={kind === "recipe" ? "No recipes yet" : "No bills of materials yet"} source="Items and the components they're made from." /> : (
          <ul className="divide-y divide-rule">
            {boms.items.map((b) => (
              <li key={b.id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
                <span className="min-w-0 flex-1">
                  <span className="block font-medium">{b.product.name} <span className="text-meta font-normal text-ink-3">makes {b.makes}</span></span>
                  <span className="block text-meta text-ink-3">{b.lines.map((l) => `${l.quantity} ${l.unit} ${l.name}`).join(" · ")}</span>
                </span>
                <span className="tabular-nums">{fmt.peso(b.costPerBatch)} a batch</span>
                {kind === "production" && may("production.edit") && wh.stores.length > 0 && (
                  <FormButton label="Make" title={`Make ${b.product.name}`} path="/inventory/production-orders" primary={false} done="Production order planned" extra={{ bomId: b.id }}
                    fields={[{ key: "warehouseId", label: "Warehouse", type: "select", options: wh.stores.map((s) => [s.id, s.name]) }, { key: "quantity", label: "Quantity", type: "number", initial: String(b.makes) }]} />
                )}
                {may("production.edit") && <StepButton label="Switch off" path={`/inventory/boms/${b.id}/off`} confirm="Switch this off? Its history stays." />}
              </li>
            ))}
          </ul>
        )}
      </Sheet>
      {kind === "production" && (
        <>
          <SectionTitle icon="lists">Production orders</SectionTitle>
          <Sheet>
            {orders.items.length === 0 ? <p className="p-4 text-sm text-ink-3">None yet. Use Make on a bill of materials.</p> : (
              <ul className="divide-y divide-rule">
                {orders.items.map((o) => (
                  <li key={o.id} className="flex flex-wrap items-center gap-3 px-4 py-2 text-sm">
                    <span className="min-w-0 flex-1 font-medium">{o.number} · {o.product.name} × {o.quantity}<span className="ml-2 text-meta font-normal text-ink-3">{o.warehouse.name} · by {o.createdBy}{o.doneAt ? ` · done ${at(o.doneAt)}` : ""}</span></span>
                    <span className="rounded-full bg-bench px-2 py-0.5 text-meta">{o.status === "draft" ? "Planned" : o.status === "done" ? "Done" : "Cancelled"}</span>
                    {o.status === "done" && <span className="tabular-nums">{fmt.peso(o.costCentavos)}</span>}
                    {o.status === "draft" && may("production.make") && <StepButton label="Done: make it" path={`/inventory/production-orders/${o.id}/done`} primary />}
                    {o.status === "draft" && may("production.edit") && <StepButton label="Cancel" path={`/inventory/production-orders/${o.id}/cancel`} />}
                  </li>
                ))}
              </ul>
            )}
          </Sheet>
        </>
      )}
    </>
  );
}

type Tab = { id: string; tableName: string; guests: number; lines: { id: string; name: string; quantity: number; note: string | null; kitchen: string }[]; totalCentavos: number };
type Ticket = { tabId: string; tableName: string; id: string; name: string; quantity: number; note: string | null; kitchen: string; sentAt: string };
const NEXT: Record<string, [string, string]> = { new: ["preparing", "Start"], preparing: ["ready", "Ready"], ready: ["served", "Served"] };

export async function TablesPage({ searchParams }: { searchParams: Search }) {
  const { fmt, may } = await context();
  if (!may("pos.view")) return <NoAccess what="tables" />;
  const warehouse = one((await searchParams).warehouse);
  const reg = await load<Register>(`/inventory/pos${warehouse ? `?warehouse=${encodeURIComponent(warehouse)}` : ""}`);
  if (!reg.shift) return (<><PageHeader title="Tables">Open a shift on the Point of sale first: tables are paid on it.</PageHeader></>);
  const [tabs, kitchen, items] = await Promise.all([
    load<{ items: Tab[] }>(`/inventory/pos/tabs?shift=${reg.shift.id}`),
    load<{ items: Ticket[] }>(`/inventory/pos/kitchen?warehouse=${reg.shift.warehouse.id}`),
    itemsOf(),
  ]);
  return (
    <>
      <PageHeader title="Tables and kitchen" actions={may("pos.sell") && (
        <FormButton label="Seat a table" title="Seat a table" path="/inventory/pos/tabs" done="Table seated" extra={{ shiftId: reg.shift.id }}
          fields={[{ key: "tableName", label: "Table" }, { key: "guests", label: "Guests", type: "number", initial: "2" }]} />
      )}>
        {reg.shift.warehouse.name} · shift {reg.shift.number}. Orders go to the kitchen as they&apos;re taken; the table pays at the end.
      </PageHeader>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="grid content-start gap-3 sm:grid-cols-2">
          {tabs.items.length === 0 && <Empty icon="company" title="No tables seated" source="Seat a table to take its order." />}
          {tabs.items.map((t) => (
            <Sheet key={t.id} className="space-y-2 p-4 text-sm">
              <p className="flex justify-between font-semibold"><span>{t.tableName}</span><span className="tabular-nums">{fmt.peso(t.totalCentavos)}</span></p>
              <ul className="text-ink-2">{t.lines.map((l) => <li key={l.id}>{l.quantity} × {l.name}{l.note ? ` (${l.note})` : ""} · {l.kitchen}</li>)}</ul>
              {may("pos.sell") && <div className="flex gap-2"><OrderAtTable tabId={t.id} items={items.filter((i) => i.priceCentavos > 0)} />{t.lines.length > 0 && <PayTable tabId={t.id} total={t.totalCentavos} label={t.tableName} />}</div>}
            </Sheet>
          ))}
        </div>
        <Sheet className="p-4">
          <SectionTitle icon="activity">Kitchen</SectionTitle>
          {kitchen.items.length === 0 ? <p className="text-sm text-ink-3">Nothing waiting.</p> : (
            <ul className="divide-y divide-rule">
              {kitchen.items.map((k) => (
                <li key={k.id} className="flex items-center gap-2 py-2 text-sm">
                  <span className="min-w-0 flex-1"><span className="font-medium">{k.quantity} × {k.name}</span><span className="block text-meta text-ink-3">{k.tableName}{k.note ? ` · ${k.note}` : ""} · {k.kitchen}</span></span>
                  {may("pos.sell") && NEXT[k.kitchen] && <StepButton label={NEXT[k.kitchen][1]} path={`/inventory/pos/tabs/${k.tabId}/lines/${k.id}`} body={{ to: NEXT[k.kitchen][0] }} />}
                </li>
              ))}
            </ul>
          )}
        </Sheet>
      </div>
    </>
  );
}
