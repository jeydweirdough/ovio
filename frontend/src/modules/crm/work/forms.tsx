"use client";

import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState, useTransition } from "react";
import { toast } from "sonner";
import { Button } from "@/src/kit/ui/button";
import { Field, Input, Textarea } from "@/src/kit/ui/field";
import { Modal } from "@/src/kit/ui/modal";
import { moveJob, payJob, saveAppointment, saveJob, setAppointmentStatus } from "./actions";
import { METHODS, type Appointment, type JobLine, type JobOrder, type Person } from "./types";

// Service work (2026-12-04, owner: finish the service kinds): booking appointments, job orders, payments.

const toCentavos = (text: string) => Math.round((Number(String(text).replace(/,/g, "")) || 0) * 100);
const control = "h-9 w-full rounded-md border border-rule-strong bg-sheet px-2 text-sm";

export function useMoney(currency: string) {
  const f = useMemo(() => new Intl.NumberFormat("en-PH", { style: "currency", currency }), [currency]);
  return (c: number) => f.format(c / 100);
}

export function BookAppointment({ staff, on }: { staff: Person[]; on: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState({ customerName: "", phone: "", service: "", withId: "", date: on, time: "09:00", minutes: "30", notes: "" });
  const [busy, start] = useTransition();
  const set = (patch: Partial<typeof v>) => setV((x) => ({ ...x, ...patch }));
  return (
    <>
      <Button variant="primary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setOpen(true)}>Book appointment</Button>
      <Modal open={open} title="Book an appointment" okText="Book" confirmLoading={busy} onCancel={() => setOpen(false)}
        onOk={() => start(async () => {
          const r = await saveAppointment(null, {
            customerName: v.customerName, phone: v.phone || null, service: v.service, withId: v.withId || null, minutes: Number(v.minutes) || 30,
            notes: v.notes || null, startsAt: new Date(`${v.date}T${v.time}:00`).toISOString(),
          });
          if (!r.ok) return void toast.error(r.error);
          toast.success(`${r.data.number} booked`);
          setOpen(false);
          router.refresh();
        })}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Customer">{(p) => <Input {...p} value={v.customerName} onChange={(e) => set({ customerName: e.target.value })} maxLength={160} />}</Field>
          <Field label="Phone" optional>{(p) => <Input {...p} value={v.phone} onChange={(e) => set({ phone: e.target.value })} maxLength={40} />}</Field>
          <Field label="Service">{(p) => <Input {...p} value={v.service} onChange={(e) => set({ service: e.target.value })} maxLength={200} placeholder="Haircut, check-up, aircon cleaning…" />}</Field>
          <Field label="With" optional>
            {(p) => (
              <select {...p} className={control} value={v.withId} onChange={(e) => set({ withId: e.target.value })}>
                <option value="">Anyone</option>
                {staff.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            )}
          </Field>
          <Field label="Date">{(p) => <Input {...p} type="date" value={v.date} onChange={(e) => set({ date: e.target.value })} />}</Field>
          <Field label="Time">{(p) => <Input {...p} type="time" value={v.time} onChange={(e) => set({ time: e.target.value })} />}</Field>
          <Field label="Minutes">{(p) => <Input {...p} inputMode="numeric" value={v.minutes} onChange={(e) => set({ minutes: e.target.value })} />}</Field>
          <Field label="Notes" optional>{(p) => <Input {...p} value={v.notes} onChange={(e) => set({ notes: e.target.value })} maxLength={500} />}</Field>
        </div>
      </Modal>
    </>
  );
}

const NEXT_STEP: Record<Appointment["status"], [string, string][]> = {
  booked: [["arrived", "Arrived"], ["no_show", "No-show"], ["cancelled", "Cancel"]],
  arrived: [["done", "Done"], ["cancelled", "Cancel"]],
  done: [], no_show: [["booked", "Book again"]], cancelled: [["booked", "Book again"]],
};

export function AppointmentSteps({ a, canEdit, canOpenJob }: { a: Appointment; canEdit: boolean; canOpenJob: boolean }) {
  const router = useRouter();
  const [busy, start] = useTransition();
  if (!canEdit) return null;
  return (
    <span className="flex flex-wrap gap-1">
      {NEXT_STEP[a.status].map(([to, label]) => (
        <Button key={to} size="sm" variant={to === "cancelled" ? "quiet" : "default"} disabled={busy}
          onClick={() => start(async () => { const r = await setAppointmentStatus(a.id, to); if (!r.ok) toast.error(r.error); else router.refresh(); })}>{label}</Button>
      ))}
      {canOpenJob && a.status === "arrived" && !a.jobId && (
        <Button size="sm" variant="primary" disabled={busy} onClick={() => start(async () => {
          const r = await saveJob(null, { customerName: a.customerName, phone: a.phone, subject: a.service, appointmentId: a.id, assignedId: a.with?.id ?? null, lines: [] });
          if (!r.ok) return void toast.error(r.error);
          router.push(`/crm/job-orders/${r.data.id}`);
        })}>Open job order</Button>
      )}
    </span>
  );
}

type LineDraft = { description: string; kind: JobLine["kind"]; quantity: string; price: string };
const draftOf = (l: JobLine): LineDraft => ({ description: l.description, kind: l.kind, quantity: String(l.quantity), price: (l.unitPriceCentavos / 100).toFixed(2) });

export function JobForm({ job, staff, currency, onSaved }: { job: JobOrder | null; staff: Person[]; currency: string; onSaved?: (j: JobOrder) => void }) {
  const router = useRouter();
  const money = useMoney(currency);
  const [busy, start] = useTransition();
  const [v, setV] = useState({
    customerName: job?.customerName ?? "", phone: job?.phone ?? "", subject: job?.subject ?? "", problem: job?.problem ?? "",
    assignedId: job?.assigned?.id ?? "", promisedOn: job?.promisedOn ?? "",
  });
  const [lines, setLines] = useState<LineDraft[]>(job?.lines.map(draftOf) ?? []);
  const set = (patch: Partial<typeof v>) => setV((x) => ({ ...x, ...patch }));
  const total = lines.reduce((s, l) => s + (Number(l.quantity) || 0) * toCentavos(l.price), 0);
  return (
    <form className="space-y-4" onSubmit={(e) => {
      e.preventDefault();
      start(async () => {
        const r = await saveJob(job?.id ?? null, {
          customerName: v.customerName, phone: v.phone || null, subject: v.subject, problem: v.problem || null, assignedId: v.assignedId || null,
          promisedOn: v.promisedOn || null, appointmentId: job?.appointmentId ?? null,
          lines: lines.filter((l) => l.description.trim()).map((l) => ({ description: l.description.trim(), kind: l.kind, quantity: Number(l.quantity) || 1, unitPriceCentavos: toCentavos(l.price) })),
        });
        if (!r.ok) return void toast.error(r.error);
        toast.success(`${r.data.number} saved`);
        if (onSaved) onSaved(r.data);
        else router.push(`/crm/job-orders/${r.data.id}`);
      });
    }}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Customer">{(p) => <Input {...p} value={v.customerName} onChange={(e) => set({ customerName: e.target.value })} maxLength={160} />}</Field>
        <Field label="Phone" optional>{(p) => <Input {...p} value={v.phone} onChange={(e) => set({ phone: e.target.value })} maxLength={40} />}</Field>
        <Field label="For" hint="The vehicle, the appliance, the patient's visit…">{(p) => <Input {...p} value={v.subject} onChange={(e) => set({ subject: e.target.value })} maxLength={200} />}</Field>
        <Field label="Assigned to" optional>
          {(p) => (
            <select {...p} className={control} value={v.assignedId} onChange={(e) => set({ assignedId: e.target.value })}>
              <option value="">Nobody yet</option>
              {staff.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
        </Field>
        <Field label="Promised on" optional>{(p) => <Input {...p} type="date" value={v.promisedOn} onChange={(e) => set({ promisedOn: e.target.value })} />}</Field>
        <Field label="Problem or request" optional>{(p) => <Textarea {...p} value={v.problem} onChange={(e) => set({ problem: e.target.value })} maxLength={1000} />}</Field>
      </div>
      <div className="rounded-xl border border-rule">
        <div className="grid grid-cols-[1fr_7rem_5rem_8rem_2.5rem] gap-2 border-b border-rule px-3 py-2 text-meta text-ink-3">
          <span>What was done</span><span>Kind</span><span className="text-right">Qty</span><span className="text-right">Price each</span><span />
        </div>
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-[1fr_7rem_5rem_8rem_2.5rem] items-center gap-2 px-3 py-1.5">
            <input className={control} value={l.description} aria-label="Description" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, description: e.target.value } : y)))} />
            <select className={control} value={l.kind} aria-label="Kind" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, kind: e.target.value as JobLine["kind"] } : y)))}>
              <option value="labour">Labour</option><option value="part">Part</option><option value="service">Service</option>
            </select>
            <input className={`${control} text-right`} inputMode="numeric" value={l.quantity} aria-label="Quantity" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, quantity: e.target.value } : y)))} />
            <input className={`${control} text-right`} inputMode="decimal" value={l.price} aria-label="Price each" onChange={(e) => setLines((x) => x.map((y, j) => (j === i ? { ...y, price: e.target.value } : y)))} />
            <Button size="sm" variant="quiet" aria-label="Remove line" icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setLines((x) => x.filter((_, j) => j !== i))} />
          </div>
        ))}
        <div className="flex items-center justify-between px-3 py-2">
          <Button size="sm" icon={<Plus className="size-3.5" aria-hidden />} onClick={() => setLines((x) => [...x, { description: "", kind: "service", quantity: "1", price: "" }])}>Add line</Button>
          <span className="font-semibold tabular-nums">Total {money(total)}</span>
        </div>
      </div>
      <Button type="submit" variant="primary" loading={busy}>{job ? "Save changes" : "Open job order"}</Button>
    </form>
  );
}

const MOVE_LABEL: Record<string, string> = { in_progress: "Start work", ready: "Mark ready", released: "Release to customer", cancelled: "Cancel job order" };

export function JobSteps({ job, canEdit, canBill, currency }: { job: JobOrder; canEdit: boolean; canBill: boolean; currency: string }) {
  const router = useRouter();
  const money = useMoney(currency);
  const [busy, start] = useTransition();
  const [paying, setPaying] = useState(false);
  const [pay, setPay] = useState({ method: "cash", amount: "", reference: "" });
  return (
    <div className="flex flex-wrap gap-2">
      {canEdit && job.next.map((to) => (
        <Button key={to} variant={to === "cancelled" ? "quiet" : to === "released" ? "primary" : "default"} disabled={busy}
          onClick={() => start(async () => { const r = await moveJob(job.id, to); if (!r.ok) toast.error(r.error); else router.refresh(); })}>{MOVE_LABEL[to] ?? to}</Button>
      ))}
      {canBill && job.balanceCentavos > 0 && !["released", "cancelled"].includes(job.status) && (
        <Button variant="primary" onClick={() => { setPay({ method: "cash", amount: (job.balanceCentavos / 100).toFixed(2), reference: "" }); setPaying(true); }}>Take payment</Button>
      )}
      <Modal open={paying} title={`Payment for ${job.number}`} okText="Record payment" confirmLoading={busy} onCancel={() => setPaying(false)}
        onOk={() => start(async () => {
          const r = await payJob(job.id, { method: pay.method, amountCentavos: toCentavos(pay.amount), reference: pay.reference || null });
          if (!r.ok) return void toast.error(r.error);
          toast.success("Payment recorded. Finance books it.");
          setPaying(false);
          router.refresh();
        })}>
        <div className="grid gap-3">
          <p className="text-sm">Left to pay: {money(job.balanceCentavos)}</p>
          <Field label="Paid by">
            {(p) => (
              <select {...p} className={control} value={pay.method} onChange={(e) => setPay((x) => ({ ...x, method: e.target.value }))}>
                {Object.entries(METHODS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
              </select>
            )}
          </Field>
          <Field label="Amount">{(p) => <Input {...p} inputMode="decimal" value={pay.amount} onChange={(e) => setPay((x) => ({ ...x, amount: e.target.value }))} />}</Field>
          <Field label="Reference" optional>{(p) => <Input {...p} value={pay.reference} onChange={(e) => setPay((x) => ({ ...x, reference: e.target.value }))} maxLength={60} />}</Field>
        </div>
      </Modal>
    </div>
  );
}
