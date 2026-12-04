"use client";

import { Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState, useTransition, type ReactNode } from "react";
import { toast } from "sonner";
import { Button } from "@/src/kit/ui/button";
import { Field, Input } from "@/src/kit/ui/field";
import { Modal } from "@/src/kit/ui/modal";
import { send } from "./actions";

// Shared pieces of the service kinds' screens (2026-12-04): a form in a dialog, a payment, a step button.

export const toCentavos = (text: string) => Math.round((Number(String(text).replace(/,/g, "")) || 0) * 100);
export const control = "h-9 w-full rounded-md border border-rule-strong bg-sheet px-2 text-sm";

export function useMoney(currency: string) {
  const f = useMemo(() => new Intl.NumberFormat("en-PH", { style: "currency", currency }), [currency]);
  return (c: number) => f.format(c / 100);
}

export type FieldDef = { key: string; label: string; type?: "text" | "date" | "money" | "number" | "select"; options?: [string, string][]; optional?: boolean; initial?: string };

/** A button that opens a form; the values go to the API (money fields as centavos, numbers as numbers). */
export function FormButton({ label, title, path, method = "post", fields, extra, primary = true, done, goTo }: {
  label: string; title: string; path: string; method?: "post" | "put"; fields: FieldDef[]; extra?: Record<string, unknown>; primary?: boolean; done: string; goTo?: string;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState<Record<string, string>>(() => Object.fromEntries(fields.map((f) => [f.key, f.initial ?? (f.options?.[0]?.[0] ?? "")])));
  const [busy, start] = useTransition();
  return (
    <>
      <Button variant={primary ? "primary" : "default"} icon={primary ? <Plus className="size-4" aria-hidden /> : undefined} onClick={() => setOpen(true)}>{label}</Button>
      <Modal open={open} title={title} okText="Save" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const body: Record<string, unknown> = { ...extra };
          for (const f of fields) {
            const raw = v[f.key] ?? "";
            if (f.optional && raw === "") body[f.key] = null;
            else body[f.key] = f.type === "money" ? toCentavos(raw) : f.type === "number" ? Number(raw) : raw;
          }
          const r = await send(method, path, body);
          if (!r.ok) return void toast.error(r.error);
          toast.success(done);
          setOpen(false);
          const next = goTo ? goTo.replace("{id}", String(r.data.id ?? "")) : null;
          if (next) router.push(next);
          else router.refresh();
        })}>
        <div className="grid gap-3 sm:grid-cols-2">
          {fields.map((f) => (
            <Field key={f.key} label={f.label} optional={f.optional}>
              {(p) => f.type === "select" ? (
                <select {...p} className={control} value={v[f.key]} onChange={(e) => setV((x) => ({ ...x, [f.key]: e.target.value }))}>
                  {f.options!.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                </select>
              ) : (
                <Input {...p} type={f.type === "date" ? "date" : "text"} inputMode={f.type === "money" ? "decimal" : f.type === "number" ? "numeric" : undefined}
                  value={v[f.key]} onChange={(e) => setV((x) => ({ ...x, [f.key]: e.target.value }))} />
              )}
            </Field>
          ))}
        </div>
      </Modal>
    </>
  );
}

/** One call, then refresh: a step like Check in, Release, Withdraw. */
export function StepButton({ label, path, body, primary, confirm }: { label: string; path: string; body?: Record<string, unknown>; primary?: boolean; confirm?: string }) {
  const router = useRouter();
  const [busy, start] = useTransition();
  return (
    <Button variant={primary ? "primary" : "default"} disabled={busy} onClick={() => {
      if (confirm && !window.confirm(confirm)) return;
      start(async () => { const r = await send("post", path, body); if (!r.ok) toast.error(r.error); else router.refresh(); });
    }}>{label}</Button>
  );
}

export function PayButton({ path, balance, currency, label = "Take payment" }: { path: string; balance: number; currency: string; label?: string }) {
  const money = useMoney(currency);
  if (balance <= 0) return null;
  return (
    <FormButton label={label} title={`Payment · ${money(balance)} left`} path={path} done="Payment recorded. Finance books it."
      fields={[
        { key: "method", label: "Paid by", type: "select", options: [["cash", "Cash"], ["card", "Card"], ["ewallet", "E-wallet"], ["bank", "Bank transfer"]] },
        { key: "amountCentavos", label: "Amount", type: "money", initial: (balance / 100).toFixed(2) },
        { key: "reference", label: "Reference", optional: true },
      ]} />
  );
}

export function Lines({ lines, money }: { lines: { description: string; quantity: number; unitPriceCentavos: number }[]; money: (c: number) => string }) {
  return (
    <ul className="divide-y divide-rule text-sm">
      {lines.map((l, i) => <li key={i} className="flex justify-between py-1.5"><span>{l.description}{l.quantity > 1 ? ` × ${l.quantity}` : ""}</span><span className="tabular-nums">{money(l.quantity * l.unitPriceCentavos)}</span></li>)}
    </ul>
  );
}

export function Money({ c, currency }: { c: number; currency: string }): ReactNode {
  const money = useMoney(currency);
  return <>{money(c)}</>;
}

/** Enrolling a student: the term, the program and its fees (2026-12-04). */
export function EnrollButton({ studentId }: { studentId: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState({ term: "", program: "", tuition: "", misc: "", other: "", otherLabel: "Other fees" });
  const [busy, start] = useTransition();
  const set = (patch: Partial<typeof v>) => setV((x) => ({ ...x, ...patch }));
  return (
    <>
      <Button variant="primary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setOpen(true)}>Enroll</Button>
      <Modal open={open} title="Enroll for a term" okText="Enroll" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const fees = [["Tuition", v.tuition], ["Miscellaneous", v.misc], [v.otherLabel || "Other fees", v.other]]
            .filter(([, amount]) => toCentavos(amount) > 0).map(([description, amount]) => ({ description, quantity: 1, unitPriceCentavos: toCentavos(amount) }));
          const r = await send("post", "/school/enrollments", { studentId, term: v.term, program: v.program, fees });
          if (!r.ok) return void toast.error(r.error);
          toast.success("Enrolled");
          setOpen(false);
          router.refresh();
        })}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Term" hint="SY 2026-2027, 1st semester…">{(p) => <Input {...p} value={v.term} onChange={(e) => set({ term: e.target.value })} />}</Field>
          <Field label="Program or level">{(p) => <Input {...p} value={v.program} onChange={(e) => set({ program: e.target.value })} />}</Field>
          <Field label="Tuition">{(p) => <Input {...p} inputMode="decimal" value={v.tuition} onChange={(e) => set({ tuition: e.target.value })} />}</Field>
          <Field label="Miscellaneous" optional>{(p) => <Input {...p} inputMode="decimal" value={v.misc} onChange={(e) => set({ misc: e.target.value })} />}</Field>
          <Field label="Other fees: what" optional>{(p) => <Input {...p} value={v.otherLabel} onChange={(e) => set({ otherLabel: e.target.value })} />}</Field>
          <Field label="Other fees: amount" optional>{(p) => <Input {...p} inputMode="decimal" value={v.other} onChange={(e) => set({ other: e.target.value })} />}</Field>
        </div>
      </Modal>
    </>
  );
}
