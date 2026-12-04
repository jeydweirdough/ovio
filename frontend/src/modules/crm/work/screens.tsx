import Link from "next/link";
import { enc, getCompanyMe, load } from "@/src/kit/lib/api";
import { makeFormat } from "@/src/kit/lib/format";
import { Empty, PageHeader, Sheet } from "@/src/kit/ui/sheet";
import { ToggleLinks } from "@/src/kit/ui/toggle-links";
import { NoAccess } from "@/src/modules/crm/components/admin/words";
import { can } from "@/src/modules/crm/lib/access";
import { AppointmentSteps, BookAppointment, JobForm, JobSteps } from "./forms";
import { APPOINTMENT_STATUS, JOB_STATUS, METHODS, type Appointment, type JobOrder, type Person } from "./types";

// Service work (2026-12-04, owner: finish the service kinds): appointments and job orders.

type Search = Promise<Record<string, string | string[] | undefined>>;
const one = (v: string | string[] | undefined) => (typeof v === "string" ? v : "");

export async function AppointmentsPage({ searchParams }: { searchParams: Search }) {
  const me = await getCompanyMe();
  if (!can(me, "appointments.view")) return <NoAccess what="appointments" />;
  const s = await searchParams;
  const data = await load<{ from: string; days: number; items: Appointment[]; staff: Person[] }>(`/appointments?days=7${one(s.on) ? `&on=${enc(one(s.on))}` : ""}`);
  const zone = me.org.timezone;
  const dayOf = (iso: string) => new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(new Date(iso));
  const time = new Intl.DateTimeFormat("en-PH", { timeZone: zone, hour: "numeric", minute: "2-digit" });
  const dayLabel = new Intl.DateTimeFormat("en-PH", { timeZone: zone, weekday: "long", day: "numeric", month: "long" });
  const days = [...Array(data.days)].map((_, i) => { const d = new Date(`${data.from}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + i); return d.toISOString().slice(0, 10); });
  const shift = (n: number) => { const d = new Date(`${data.from}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  return (
    <>
      <PageHeader title="Appointments" actions={can(me, "appointments.edit") && <BookAppointment staff={data.staff} on={data.from} />}
        tools={<ToggleLinks current="" options={[{ value: "prev", label: "← Week before", href: `/crm/appointments?on=${shift(-7)}` }, { value: "now", label: "This week", href: "/crm/appointments" }, { value: "next", label: "Week after →", href: `/crm/appointments?on=${shift(7)}` }]} />}>
        Who is coming, for what, and with whom. A staff member can&apos;t be booked twice at the same time.
      </PageHeader>
      <div className="space-y-4">
        {days.map((d) => {
          const rows = data.items.filter((a) => dayOf(a.startsAt) === d);
          return (
            <Sheet key={d} className="p-4">
              <h2 className="mb-2 text-sm font-semibold">{dayLabel.format(new Date(`${d}T12:00:00Z`))}</h2>
              {rows.length === 0 ? <p className="text-sm text-ink-3">No appointments.</p> : (
                <ul className="divide-y divide-rule">
                  {rows.map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                      <span className="w-20 font-semibold tabular-nums">{time.format(new Date(a.startsAt))}</span>
                      <span className="min-w-0 flex-1">
                        <span className="block font-medium text-ink">{a.customerName} · {a.service}</span>
                        <span className="block text-meta text-ink-3">{a.number} · {a.minutes} min{a.with ? ` · with ${a.with.name}` : ""}{a.phone ? ` · ${a.phone}` : ""}{a.notes ? ` · ${a.notes}` : ""}</span>
                      </span>
                      <span className="rounded-full bg-bench px-2 py-0.5 text-meta">{APPOINTMENT_STATUS[a.status]}</span>
                      {a.jobId && <Link href={`/crm/job-orders/${a.jobId}`} className="text-meta text-hema hover:underline">Job order</Link>}
                      <AppointmentSteps a={a} canEdit={can(me, "appointments.edit")} canOpenJob={can(me, "jobs.edit")} />
                    </li>
                  ))}
                </ul>
              )}
            </Sheet>
          );
        })}
      </div>
    </>
  );
}

export async function JobOrdersPage({ searchParams }: { searchParams: Search }) {
  const me = await getCompanyMe();
  if (!can(me, "jobs.view")) return <NoAccess what="job orders" />;
  const s = await searchParams;
  const show = one(s.show) || "open";
  const fmt = makeFormat(me.org);
  const data = await load<{ items: JobOrder[]; staff: Person[] }>(`/job-orders?status=${enc(show === "all" ? "" : show)}&q=${enc(one(s.q))}`);
  return (
    <>
      <PageHeader title="Job orders" actions={can(me, "jobs.edit") && <Link href="/crm/job-orders/new" className="rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground">New job order</Link>}
        tools={<ToggleLinks current={show} options={[["open", "Open"], ["ready", "Ready"], ["released", "Released"], ["all", "All"]].map(([value, label]) => ({ value, label, href: `/crm/job-orders?show=${value}` }))} />}>
        Work received, done and released. A job order is released once it&apos;s paid in full; Finance books each payment.
      </PageHeader>
      <Sheet>
        {data.items.length === 0 ? <Empty icon="orders" title="No job orders here" source="Job orders opened here, or from an arrived appointment." /> : (
          <ul className="divide-y divide-rule">
            {data.items.map((j) => (
              <li key={j.id} className="relative flex flex-wrap items-center gap-3 px-4 py-3 text-sm hover:bg-bench/40">
                <span className="min-w-0 flex-1">
                  <Link href={`/crm/job-orders/${j.id}`} className="font-medium text-ink after:absolute after:inset-0">{j.number} · {j.customerName}</Link>
                  <span className="block text-meta text-ink-3">{j.subject}{j.assigned ? ` · ${j.assigned.name}` : ""}{j.promisedOn ? ` · promised ${fmt.dateLabel(j.promisedOn)}` : ""}</span>
                </span>
                <span className="rounded-full bg-bench px-2 py-0.5 text-meta">{JOB_STATUS[j.status]}</span>
                <span className="w-32 text-right tabular-nums">{fmt.peso(j.totalCentavos)}{j.balanceCentavos > 0 && j.paidCentavos > 0 ? <span className="block text-meta text-ink-3">{fmt.peso(j.balanceCentavos)} left</span> : null}</span>
              </li>
            ))}
          </ul>
        )}
      </Sheet>
    </>
  );
}

export async function NewJobOrderPage() {
  const me = await getCompanyMe();
  if (!can(me, "jobs.edit")) return <NoAccess what="job orders" />;
  const data = await load<{ staff: Person[] }>("/job-orders?status=open");
  return (
    <>
      <PageHeader title="New job order">What came in, for whom, and the work to be done.</PageHeader>
      <Sheet className="p-5"><JobForm job={null} staff={data.staff} currency={me.org.currency} /></Sheet>
    </>
  );
}

export async function JobOrderPage({ params }: { params: Promise<{ id: string }> }) {
  const me = await getCompanyMe();
  if (!can(me, "jobs.view")) return <NoAccess what="job orders" />;
  const { id } = await params;
  const fmt = makeFormat(me.org);
  const [job, list] = await Promise.all([load<JobOrder>(`/job-orders/${enc(id)}`), load<{ staff: Person[] }>("/job-orders?status=open")]);
  const editable = can(me, "jobs.edit") && !["released", "cancelled"].includes(job.status);
  return (
    <>
      <PageHeader title={`${job.number} · ${job.customerName}`} actions={<JobSteps job={job} canEdit={can(me, "jobs.edit")} canBill={can(me, "jobs.bill")} currency={me.org.currency} />}>
        {JOB_STATUS[job.status]} · {job.subject} · total {fmt.peso(job.totalCentavos)}, paid {fmt.peso(job.paidCentavos)}
      </PageHeader>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <Sheet className="p-5">
          {editable ? <JobForm job={job} staff={list.staff} currency={me.org.currency} /> : (
            <ul className="divide-y divide-rule text-sm">
              {job.lines.map((l, i) => <li key={i} className="flex justify-between py-2"><span>{l.description} × {l.quantity}</span><span className="tabular-nums">{fmt.peso(l.quantity * l.unitPriceCentavos)}</span></li>)}
            </ul>
          )}
        </Sheet>
        <Sheet className="p-4 text-sm">
          <h2 className="mb-2 font-semibold">Payments</h2>
          {job.payments.length === 0 ? <p className="text-ink-3">None yet.</p> : (
            <ul className="space-y-1">
              {job.payments.map((p) => <li key={p.no} className="flex justify-between"><span>{fmt.dateLabel(p.on)} · {METHODS[p.method]}{p.reference ? ` (${p.reference})` : ""}</span><span className="tabular-nums">{fmt.peso(p.amountCentavos)}</span></li>)}
            </ul>
          )}
          <p className="mt-3 flex justify-between border-t border-rule pt-2 font-semibold"><span>Left to pay</span><span className="tabular-nums">{fmt.peso(job.balanceCentavos)}</span></p>
        </Sheet>
      </div>
    </>
  );
}
