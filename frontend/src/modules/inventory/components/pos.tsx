"use client";

import { Banknote, CreditCard, Minus, Plus, Printer, Smartphone, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, useTransition } from "react";
import { toast } from "sonner";
import { closeShift, findItems, openShift, ringUp, voidSale } from "@/src/modules/inventory/actions/pos";
import type { PosItem, PosSale, Register } from "@/src/modules/inventory/lib/pos-types";
import { Button } from "@/src/kit/ui/button";
import { Field, Input } from "@/src/kit/ui/field";
import { Modal } from "@/src/kit/ui/modal";

// The counter (point of sale, 2026-12-04, owner: finish the Retail store kind): find or scan an item, add it to the
// sale, take the payment, print the receipt. The register keeps the sale on screen until it's paid.

type Line = { item: PosItem; quantity: number; discountCentavos: number };
type Method = "cash" | "card" | "ewallet";
const METHODS: { key: Method; label: string; icon: React.ReactNode }[] = [
  { key: "cash", label: "Cash", icon: <Banknote className="size-4" aria-hidden /> },
  { key: "card", label: "Card", icon: <CreditCard className="size-4" aria-hidden /> },
  { key: "ewallet", label: "E-wallet", icon: <Smartphone className="size-4" aria-hidden /> },
];

const toCentavos = (text: string) => Math.round((Number(text.replace(/,/g, "")) || 0) * 100);

function lineTotal(l: Line): number {
  const net = l.item.priceCentavos * l.quantity - l.discountCentavos;
  return l.item.taxInclusive ? net : net + Math.round((net * l.item.taxRateBp) / 10_000);
}

export function PosRegister({ data, currency }: { data: Register; currency: string }) {
  const money = useMemo(() => new Intl.NumberFormat("en-PH", { style: "currency", currency }), [currency]);
  const peso = (c: number) => money.format(c / 100);
  const router = useRouter();
  const [busy, start] = useTransition();
  const shift = data.shift;

  if (data.stores.length === 0) return <p className="text-sm text-ink-2">Add a warehouse first: each store sells from one.</p>;
  if (!data.warehouseId)
    return (
      <div className="space-y-3">
        <p className="text-sm text-ink-2">Which store is this register in?</p>
        <div className="flex flex-wrap gap-2">
          {data.stores.map((s) => (
            <Link key={s.id} href={`/inventory/pos?warehouse=${s.id}`} className="rounded-lg border border-rule px-4 py-2 text-sm font-medium hover:bg-bench">
              {s.name}
            </Link>
          ))}
        </div>
      </div>
    );
  if (!shift) return <OpenShift warehouseId={data.warehouseId} store={data.stores.find((s) => s.id === data.warehouseId)?.name ?? ""} canSell={data.can.sell} />;
  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
      <Sale data={data} peso={peso} busy={busy} start={start} onDone={() => router.refresh()} />
      <aside className="space-y-4">
        <ShiftCard data={data} peso={peso} />
        <RecentSales sales={data.sales} peso={peso} canVoid={data.can.void} />
      </aside>
    </div>
  );
}

function OpenShift({ warehouseId, store, canSell }: { warehouseId: string; store: string; canSell: boolean }) {
  const router = useRouter();
  const [cash, setCash] = useState("");
  const [busy, start] = useTransition();
  if (!canSell) return <p className="text-sm text-ink-2">No shift is open in {store}. A cashier opens one to sell.</p>;
  return (
    <form
      className="max-w-sm space-y-3 rounded-xl border border-rule bg-sheet p-5"
      onSubmit={(e) => {
        e.preventDefault();
        start(async () => {
          const r = await openShift(warehouseId, toCentavos(cash));
          if (!r.ok) return void toast.error(r.error);
          toast.success(`Shift ${r.data.number} open`);
          router.refresh();
        });
      }}
    >
      <h2 className="font-semibold">Open a shift in {store}</h2>
      <Field label="Cash in the drawer" hint="What the drawer starts with, for change.">
        {(p) => <Input {...p} inputMode="decimal" value={cash} onChange={(e) => setCash(e.target.value)} placeholder="0.00" />}
      </Field>
      <Button type="submit" variant="primary" loading={busy}>Open shift</Button>
    </form>
  );
}

function Sale({ data, peso, busy, start, onDone }: { data: Register; peso: (c: number) => string; busy: boolean; start: (f: () => Promise<void>) => void; onDone: () => void }) {
  const shift = data.shift!;
  const [q, setQ] = useState("");
  const [found, setFound] = useState<PosItem[]>([]);
  const [lines, setLines] = useState<Line[]>([]);
  const [method, setMethod] = useState<Method>("cash");
  const [tendered, setTendered] = useState("");
  const [ref, setRef] = useState("");
  const [customer, setCustomer] = useState("");
  const [tin, setTin] = useState("");
  const [receipt, setReceipt] = useState<PosSale | null>(null);
  const clientId = useRef(crypto.randomUUID());
  const search = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const term = q.trim();
    if (!term) return;
    const t = window.setTimeout(async () => {
      const r = await findItems(shift.warehouse.id, term);
      if (r.ok) setFound(r.data);
    }, 200);
    return () => window.clearTimeout(t);
  }, [q, shift.warehouse.id]);

  const add = (item: PosItem) => {
    setLines((now) => {
      const at = now.findIndex((l) => l.item.id === item.id);
      if (at >= 0) return now.map((l, i) => (i === at ? { ...l, quantity: l.quantity + 1 } : l));
      return [...now, { item, quantity: 1, discountCentavos: 0 }];
    });
    setQ("");
    setFound([]);
    search.current?.focus();
  };
  const total = lines.reduce((s, l) => s + lineTotal(l), 0);
  const cash = toCentavos(tendered);

  const pay = () =>
    start(async () => {
      const r = await ringUp({
        shiftId: shift.id, clientId: clientId.current, paymentMethod: method, tenderedCentavos: method === "cash" ? cash : total,
        paymentRef: ref.trim() || null, customerName: customer.trim() || null, customerTin: tin.trim() || null,
        lines: lines.map((l) => ({ productId: l.item.id, quantity: l.quantity, discountCentavos: l.discountCentavos })),
      });
      if (!r.ok) return void toast.error(r.error);
      setReceipt(r.data);
      setLines([]);
      setTendered("");
      setRef("");
      setCustomer("");
      setTin("");
      clientId.current = crypto.randomUUID();
      onDone();
    });

  return (
    <section className="space-y-4">
      <div className="relative">
        <Input
          ref={search}
          autoFocus
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && found[0]) {
              e.preventDefault();
              add(found[0]);
            }
          }}
          placeholder="Scan a barcode, or type an item's name or SKU"
          aria-label="Find an item"
        />
        {q.trim() && found.length > 0 && (
          <ul className="absolute z-20 mt-1 max-h-80 w-full overflow-auto rounded-lg border border-rule bg-sheet shadow-lg">
            {found.map((it) => (
              <li key={it.id}>
                <button type="button" className="flex w-full items-center gap-3 px-3 py-2 text-left text-sm hover:bg-bench" onClick={() => add(it)}>
                  <span className="min-w-0 flex-1">
                    <span className="block font-medium text-ink">{it.name}</span>
                    <span className="block text-meta text-ink-3">{it.sku}{it.available != null ? ` · ${it.available} in stock` : " · service"}</span>
                  </span>
                  <span className="tabular-nums">{peso(it.priceCentavos)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="rounded-xl border border-rule bg-sheet">
        {lines.length === 0 ? (
          <p className="p-6 text-center text-sm text-ink-3">Nothing in this sale yet. Scan or search for an item.</p>
        ) : (
          <ul className="divide-y divide-rule">
            {lines.map((l, i) => (
              <li key={l.item.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                <span className="min-w-0 flex-1">
                  <span className="block font-medium text-ink">{l.item.name}</span>
                  <span className="block text-meta text-ink-3">{peso(l.item.priceCentavos)} each{l.item.available != null && l.quantity > l.item.available ? ` · only ${l.item.available} in stock` : ""}</span>
                </span>
                <span className="flex items-center gap-1">
                  <Button size="sm" aria-label="One less" icon={<Minus className="size-3.5" aria-hidden />} onClick={() => setLines((now) => now.map((x, j) => (j === i ? { ...x, quantity: Math.max(1, x.quantity - 1) } : x)))} />
                  <input className="h-8 w-14 rounded border border-rule-strong bg-sheet text-center tabular-nums" inputMode="numeric" value={l.quantity} aria-label={`Quantity of ${l.item.name}`}
                    onChange={(e) => setLines((now) => now.map((x, j) => (j === i ? { ...x, quantity: Math.max(1, Number(e.target.value) || 1) } : x)))} />
                  <Button size="sm" aria-label="One more" icon={<Plus className="size-3.5" aria-hidden />} onClick={() => setLines((now) => now.map((x, j) => (j === i ? { ...x, quantity: x.quantity + 1 } : x)))} />
                </span>
                <input className="h-8 w-24 rounded border border-rule-strong bg-sheet px-2 text-right tabular-nums" inputMode="decimal" placeholder="Discount" aria-label={`Discount on ${l.item.name}`}
                  onChange={(e) => setLines((now) => now.map((x, j) => (j === i ? { ...x, discountCentavos: toCentavos(e.target.value) } : x)))} />
                <span className="w-28 text-right font-semibold tabular-nums">{peso(lineTotal(l))}</span>
                <Button size="sm" variant="quiet" aria-label={`Remove ${l.item.name}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setLines((now) => now.filter((_, j) => j !== i))} />
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="space-y-4 rounded-xl border border-rule bg-sheet p-4">
        <div className="flex items-baseline justify-between">
          <span className="text-sm text-ink-2">Total</span>
          <span className="text-3xl font-semibold tabular-nums">{peso(total)}</span>
        </div>
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Paid by">
          {METHODS.map((m) => (
            <button key={m.key} type="button" role="radio" aria-checked={method === m.key} onClick={() => setMethod(m.key)}
              className={`flex items-center gap-2 rounded-lg border px-4 py-2 text-sm ${method === m.key ? "border-foreground bg-bench font-semibold" : "border-rule hover:bg-bench/50"}`}>
              {m.icon}
              {m.label}
            </button>
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {method === "cash" ? (
            <Field label="Cash given" hint={cash >= total && total > 0 ? `Change: ${peso(cash - total)}` : undefined}>
              {(p) => <Input {...p} inputMode="decimal" value={tendered} onChange={(e) => setTendered(e.target.value)} placeholder="0.00" />}
            </Field>
          ) : (
            <Field label="Reference" optional hint="Approval code or transaction number.">
              {(p) => <Input {...p} value={ref} onChange={(e) => setRef(e.target.value)} maxLength={60} />}
            </Field>
          )}
          <Field label="Customer" optional>
            {(p) => <Input {...p} value={customer} onChange={(e) => setCustomer(e.target.value)} maxLength={160} />}
          </Field>
          <Field label="Customer TIN" optional>
            {(p) => <Input {...p} value={tin} onChange={(e) => setTin(e.target.value)} maxLength={20} />}
          </Field>
        </div>
        <Button variant="primary" size="lg" className="w-full" loading={busy} disabled={!data.can.sell || lines.length === 0 || (method === "cash" && cash < total)} onClick={pay}>
          Charge {peso(total)}
        </Button>
      </div>

      <Modal open={receipt != null} title={receipt ? `Sale ${receipt.number}` : ""} onCancel={() => setReceipt(null)}
        footer={receipt && (
          <div className="flex justify-end gap-2">
            <Link className="inline-flex items-center gap-2 rounded-md border border-rule px-3 py-2 text-sm hover:bg-bench" href={`/inventory/print/pos/${receipt.id}?auto=1`} target="_blank">
              <Printer className="size-4" aria-hidden /> Print receipt
            </Link>
            <Button variant="primary" onClick={() => setReceipt(null)}>Next sale</Button>
          </div>
        )}>
        {receipt && (
          <div className="space-y-1 text-sm">
            <p className="text-2xl font-semibold tabular-nums">{peso(receipt.totalCentavos)}</p>
            <p>Paid by {receipt.paymentLabel}{receipt.paymentMethod === "cash" ? ` · ${peso(receipt.tenderedCentavos)} given` : ""}</p>
            {receipt.paymentMethod === "cash" && <p className="text-lg font-semibold">Change {peso(receipt.changeCentavos)}</p>}
          </div>
        )}
      </Modal>
    </section>
  );
}

function ShiftCard({ data, peso }: { data: Register; peso: (c: number) => string }) {
  const shift = data.shift!;
  const router = useRouter();
  const [closing, setClosing] = useState(false);
  const [counted, setCounted] = useState("");
  const [note, setNote] = useState("");
  const [busy, start] = useTransition();
  const t = shift.totals;
  const diff = toCentavos(counted) - t.expectedCashCentavos;
  return (
    <div className="space-y-2 rounded-xl border border-rule bg-sheet p-4 text-sm">
      <div className="flex items-center justify-between">
        <span className="font-semibold">Shift {shift.number}</span>
        <span className="text-meta text-ink-3">{shift.warehouse.name}</span>
      </div>
      <p className="text-meta text-ink-3">Opened by {shift.openedBy} with {peso(shift.openingCashCentavos)}</p>
      <dl className="grid grid-cols-2 gap-y-1">
        <dt className="text-ink-2">Sales</dt><dd className="text-right tabular-nums">{t.salesCount}{t.voided ? ` (${t.voided} voided)` : ""}</dd>
        <dt className="text-ink-2">Cash</dt><dd className="text-right tabular-nums">{peso(t.byMethod.cash.totalCentavos)}</dd>
        <dt className="text-ink-2">Card</dt><dd className="text-right tabular-nums">{peso(t.byMethod.card.totalCentavos)}</dd>
        <dt className="text-ink-2">E-wallet</dt><dd className="text-right tabular-nums">{peso(t.byMethod.ewallet.totalCentavos)}</dd>
        <dt className="font-semibold">Drawer should hold</dt><dd className="text-right font-semibold tabular-nums">{peso(t.expectedCashCentavos)}</dd>
      </dl>
      {data.can.close && <Button className="w-full" onClick={() => setClosing(true)}>Close shift</Button>}
      <Modal open={closing} title={`Close shift ${shift.number}`} onCancel={() => setClosing(false)} okText="Close shift" confirmLoading={busy}
        onOk={() => start(async () => {
          const r = await closeShift(shift.id, toCentavos(counted), note.trim() || null);
          if (!r.ok) return void toast.error(r.error);
          toast.success(`Shift ${r.data.number} closed. Finance books its sales.`);
          setClosing(false);
          router.refresh();
        })}>
        <div className="space-y-3">
          <p className="text-sm">Count the cash in the drawer. It should hold {peso(t.expectedCashCentavos)}.</p>
          <Field label="Cash counted" hint={counted ? (diff === 0 ? "It matches." : `${diff < 0 ? "Short" : "Over"} by ${peso(Math.abs(diff))}.`) : undefined}>
            {(p) => <Input {...p} inputMode="decimal" value={counted} onChange={(e) => setCounted(e.target.value)} placeholder="0.00" />}
          </Field>
          <Field label="Note" optional>
            {(p) => <Input {...p} value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} />}
          </Field>
        </div>
      </Modal>
    </div>
  );
}

function RecentSales({ sales, peso, canVoid }: { sales: PosSale[]; peso: (c: number) => string; canVoid: boolean }) {
  const [voiding, setVoiding] = useState<PosSale | null>(null);
  const [reason, setReason] = useState("");
  const [busy, start] = useTransition();
  return (
    <div className="rounded-xl border border-rule bg-sheet">
      <h3 className="border-b border-rule px-4 py-2 text-sm font-semibold">This shift&apos;s sales</h3>
      {sales.length === 0 ? (
        <p className="px-4 py-3 text-sm text-ink-3">None yet.</p>
      ) : (
        <ul className="max-h-96 divide-y divide-rule overflow-auto">
          {sales.map((s) => (
            <li key={s.id} className="flex items-center gap-2 px-4 py-2 text-sm">
              <span className="min-w-0 flex-1">
                <Link href={`/inventory/print/pos/${s.id}`} target="_blank" className={`font-medium hover:underline ${s.status === "voided" ? "text-ink-3 line-through" : "text-ink"}`}>{s.number}</Link>
                <span className="block text-meta text-ink-3">{s.paymentLabel} · {new Date(s.soldAt).toLocaleTimeString("en-PH", { hour: "numeric", minute: "2-digit" })}</span>
              </span>
              <span className="tabular-nums">{peso(s.totalCentavos)}</span>
              {canVoid && s.status === "completed" && <Button size="sm" variant="quiet" onClick={() => { setVoiding(s); setReason(""); }}>Void</Button>}
            </li>
          ))}
        </ul>
      )}
      <Modal open={voiding != null} title={voiding ? `Void ${voiding.number}` : ""} onCancel={() => setVoiding(null)} okText="Void sale" confirmLoading={busy}
        okButtonProps={{ disabled: reason.trim().length < 3 }}
        onOk={() => start(async () => {
          if (!voiding) return;
          const r = await voidSale(voiding.id, reason.trim());
          if (!r.ok) return void toast.error(r.error);
          toast.success(`${r.data.number} voided; its items are back in stock.`);
          setVoiding(null);
        })}>
        <Field label="Why">
          {(p) => <Input {...p} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} />}
        </Field>
      </Modal>
    </div>
  );
}
