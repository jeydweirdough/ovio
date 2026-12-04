"use client";

import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { toast } from "sonner";
import { send } from "@/src/kit/simple/actions";
import { control, toCentavos } from "@/src/kit/simple/parts";
import { Button } from "@/src/kit/ui/button";
import { Field, Input } from "@/src/kit/ui/field";
import { Modal } from "@/src/kit/ui/modal";

// Making things (2026-12-04): a bill of materials or recipe, and ordering dishes at a table.

type Item = { id: string; name: string; sku: string };

export function BomButton({ items, kind }: { items: Item[]; kind: "production" | "recipe" }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, start] = useTransition();
  const [productId, setProductId] = useState(items[0]?.id ?? "");
  const [makes, setMakes] = useState("1");
  const [lines, setLines] = useState<{ componentId: string; quantity: string }[]>([{ componentId: items[0]?.id ?? "", quantity: "1" }]);
  const word = kind === "recipe" ? "recipe" : "bill of materials";
  return (
    <>
      <Button variant="primary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setOpen(true)}>New {word}</Button>
      <Modal open={open} title={`New ${word}`} okText="Save" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const r = await send("post", "/inventory/boms", { productId, kind, makes: Number(makes) || 1, lines: lines.map((l) => ({ componentId: l.componentId, quantity: Number(l.quantity) || 1 })) });
          if (!r.ok) return void toast.error(r.error);
          toast.success("Saved");
          setOpen(false);
          router.refresh();
        })}>
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={kind === "recipe" ? "Dish" : "Item made"}>
              {(p) => <select {...p} className={control} value={productId} onChange={(e) => setProductId(e.target.value)}>{items.map((i) => <option key={i.id} value={i.id}>{i.name} · {i.sku}</option>)}</select>}
            </Field>
            <Field label={kind === "recipe" ? "Servings it makes" : "Quantity one batch makes"}>{(p) => <Input {...p} inputMode="numeric" value={makes} onChange={(e) => setMakes(e.target.value)} />}</Field>
          </div>
          <p className="text-sm font-medium">{kind === "recipe" ? "Ingredients" : "Components"}</p>
          {lines.map((l, i) => (
            <div key={i} className="grid grid-cols-[1fr_6rem_2.5rem] gap-2">
              <select className={control} value={l.componentId} aria-label="Component" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, componentId: e.target.value } : y)))}>
                {items.map((it) => <option key={it.id} value={it.id}>{it.name} · {it.sku}</option>)}
              </select>
              <input className={`${control} text-right`} inputMode="numeric" value={l.quantity} aria-label="Quantity" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, quantity: e.target.value } : y)))} />
              <Button size="sm" variant="quiet" aria-label="Remove" icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setLines((x) => x.filter((_, j) => j !== i))} />
            </div>
          ))}
          <Button size="sm" icon={<Plus className="size-3.5" aria-hidden />} onClick={() => setLines((x) => [...x, { componentId: items[0]?.id ?? "", quantity: "1" }])}>Add {kind === "recipe" ? "ingredient" : "component"}</Button>
        </div>
      </Modal>
    </>
  );
}

export function OrderAtTable({ tabId, items }: { tabId: string; items: (Item & { priceCentavos: number })[] }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, start] = useTransition();
  const [picked, setPicked] = useState<Record<string, { quantity: number; note: string }>>({});
  const [q, setQ] = useState("");
  const shown = items.filter((i) => !q || i.name.toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <Button size="sm" variant="primary" onClick={() => { setPicked({}); setOpen(true); }}>Order</Button>
      <Modal open={open} title="Order for this table" okText="Send to kitchen" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const chosen = Object.entries(picked).filter(([, v]) => v.quantity > 0).map(([productId, v]) => ({ productId, quantity: v.quantity, note: v.note || null }));
          if (!chosen.length) return void toast.error("Pick at least one dish.");
          const r = await send("post", `/inventory/pos/tabs/${tabId}/order`, { items: chosen });
          if (!r.ok) return void toast.error(r.error);
          toast.success("Sent to the kitchen");
          setOpen(false);
          router.refresh();
        })}>
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a dish" aria-label="Find a dish" />
        <ul className="mt-2 max-h-80 divide-y divide-rule overflow-auto">
          {shown.map((i) => (
            <li key={i.id} className="flex items-center gap-2 py-1.5 text-sm">
              <span className="min-w-0 flex-1">{i.name}</span>
              <input className="h-8 w-28 rounded border border-rule-strong px-2 text-xs" placeholder="Note" value={picked[i.id]?.note ?? ""} aria-label={`Note for ${i.name}`}
                onChange={(e) => setPicked((x) => ({ ...x, [i.id]: { quantity: x[i.id]?.quantity ?? 1, note: e.target.value } }))} />
              <input className="h-8 w-14 rounded border border-rule-strong text-center" inputMode="numeric" value={picked[i.id]?.quantity ?? 0} aria-label={`How many ${i.name}`}
                onChange={(e) => setPicked((x) => ({ ...x, [i.id]: { quantity: Number(e.target.value) || 0, note: x[i.id]?.note ?? "" } }))} />
            </li>
          ))}
        </ul>
      </Modal>
    </>
  );
}

export function PayTable({ tabId, total, label }: { tabId: string; total: number; label: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, start] = useTransition();
  const [method, setMethod] = useState("cash");
  const [cash, setCash] = useState("");
  return (
    <>
      <Button size="sm" onClick={() => setOpen(true)}>Bill out</Button>
      <Modal open={open} title={`Bill out · ${label}`} okText="Paid" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const r = await send("post", `/inventory/pos/tabs/${tabId}/pay`, { paymentMethod: method, tenderedCentavos: method === "cash" ? toCentavos(cash) : total });
          if (!r.ok) return void toast.error(r.error);
          toast.success(`Paid: ${String(r.data.number)}`);
          setOpen(false);
          window.open(`/inventory/print/pos/${String(r.data.id)}?auto=1`, "_blank");
          router.refresh();
        })}>
        <div className="grid gap-3">
          <Field label="Paid by">{(p) => <select {...p} className={control} value={method} onChange={(e) => setMethod(e.target.value)}><option value="cash">Cash</option><option value="card">Card</option><option value="ewallet">E-wallet</option></select>}</Field>
          {method === "cash" && <Field label="Cash given">{(p) => <Input {...p} inputMode="decimal" value={cash} onChange={(e) => setCash(e.target.value)} />}</Field>}
        </div>
      </Modal>
    </>
  );
}
