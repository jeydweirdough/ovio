import Link from "next/link";
import { enc, getCompanyMe, load } from "@/src/kit/lib/api";
import { makeFormat } from "@/src/kit/lib/format";
import { Empty, PageHeader, SectionTitle, Sheet } from "@/src/kit/ui/sheet";
import { ToggleLinks } from "@/src/kit/ui/toggle-links";
import { NoAccess } from "@/src/modules/crm/components/admin/words";
import { can } from "@/src/modules/crm/lib/access";
import { EnrollButton, FormButton, Lines, PayButton, StepButton } from "@/src/kit/simple/parts";

// The service kinds' screens (2026-12-04, owner: finish the service kinds): hotel, school, projects, loans.

type Search = Promise<Record<string, string | string[] | undefined>>;
type Params = Promise<{ id: string }>;
type Line = { description: string; quantity: number; unitPriceCentavos: number };
type Payment = { no: number; on: string; method: string; amountCentavos: number; reference: string | null; interestCentavos?: number; principalCentavos?: number };
type Billed = { id: string; number: string; customerName: string; lines: Line[]; totalCentavos: number; paidCentavos: number; balanceCentavos: number; payments: Payment[] };
const one = (v: string | string[] | undefined) => (typeof v === "string" ? v : "");
const METHOD: Record<string, string> = { cash: "Cash", card: "Card", ewallet: "E-wallet", bank: "Bank transfer" };

async function ctx() {
  const me = await getCompanyMe();
  return { me, fmt: makeFormat(me.org), currency: me.org.currency };
}

function Payments({ items, fmt }: { items: Payment[]; fmt: ReturnType<typeof makeFormat> }) {
  if (!items.length) return <p className="text-sm text-ink-3">No payments yet.</p>;
  return (
    <ul className="space-y-1 text-sm">
      {items.map((p) => (
        <li key={p.no} className="flex justify-between gap-3">
          <span>{fmt.dateLabel(p.on)} · {METHOD[p.method] ?? p.method}{p.reference ? ` (${p.reference})` : ""}{p.interestCentavos != null ? ` · interest ${fmt.peso(p.interestCentavos)}, principal ${fmt.peso(p.principalCentavos ?? 0)}` : ""}</span>
          <span className="tabular-nums">{fmt.peso(p.amountCentavos)}</span>
        </li>
      ))}
    </ul>
  );
}

function BillCard({ doc, fmt, currency, payPath, canPay }: { doc: Billed; fmt: ReturnType<typeof makeFormat>; currency: string; payPath: string; canPay: boolean }) {
  return (
    <Sheet className="space-y-3 p-4">
      <Lines lines={doc.lines} money={fmt.peso} />
      <p className="flex justify-between border-t border-rule pt-2 font-semibold"><span>Total</span><span className="tabular-nums">{fmt.peso(doc.totalCentavos)}</span></p>
      <Payments items={doc.payments} fmt={fmt} />
      <p className="flex justify-between font-semibold"><span>Left to pay</span><span className="tabular-nums">{fmt.peso(doc.balanceCentavos)}</span></p>
      {canPay && <PayButton path={payPath} balance={doc.balanceCentavos} currency={currency} />}
    </Sheet>
  );
}

// --- hotel ---------------------------------------------------------------------------------------------------------

type Room = { id: string; name: string; roomType: string; rateCentavos: number; isActive: boolean };
type Stay = Billed & { room: Room; arrivesOn: string; leavesOn: string; nights: number; guests: number; status: string; next: string[] };
const STAY: Record<string, string> = { booked: "Booked", checked_in: "In house", checked_out: "Checked out", cancelled: "Cancelled" };
const STAY_STEP: Record<string, string> = { checked_in: "Check in", checked_out: "Check out", cancelled: "Cancel" };

export async function HotelPage() {
  const { me, fmt } = await ctx();
  if (!can(me, "rooms.view")) return <NoAccess what="the front desk" />;
  const d = await load<{ on: string; rooms: (Room & { stay: Stay | null })[]; upcoming: Stay[]; arriving: number; leaving: number }>("/hotel");
  const rooms = d.rooms.filter((r) => r.isActive);
  return (
    <>
      <PageHeader title="Front desk" actions={can(me, "rooms.edit") && (
        <span className="flex gap-2">
          <FormButton label="Add room" title="Add a room" path="/hotel/rooms" primary={false} done="Room added"
            fields={[{ key: "name", label: "Room" }, { key: "roomType", label: "Type", initial: "Standard" }, { key: "rateCentavos", label: "Rate a night", type: "money" }]} />
          {rooms.length > 0 && (
            <FormButton label="Book a stay" title="Book a stay" path="/hotel/stays" done="Stay booked" goTo="/crm/hotel/stays/{id}"
              fields={[{ key: "customerName", label: "Guest" }, { key: "phone", label: "Phone", optional: true },
                { key: "roomId", label: "Room", type: "select", options: rooms.map((r) => [r.id, `${r.name} · ${r.roomType} · ${fmt.peso(r.rateCentavos)}`]) },
                { key: "guests", label: "Guests", type: "number", initial: "1" }, { key: "arrivesOn", label: "Arrives", type: "date", initial: d.on }, { key: "leavesOn", label: "Leaves", type: "date" }]} />
          )}
        </span>
      )}>
        {fmt.dateLabel(d.on)}: {d.arriving} arriving, {d.leaving} leaving. A room is never booked twice for a night; a guest checks out once the bill is paid.
      </PageHeader>
      {rooms.length === 0 ? <Empty icon="company" title="No rooms yet" source="Add each room with its rate a night." /> : (
        <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {rooms.map((r) => (
            <Sheet key={r.id} className={`p-4 ${r.stay ? "ring-1 ring-hema" : ""}`}>
              <p className="flex justify-between font-semibold"><span>{r.name}</span><span className="text-meta font-normal text-ink-3">{r.roomType}</span></p>
              {r.stay ? <Link href={`/crm/hotel/stays/${r.stay.id}`} className="mt-1 block text-sm text-hema hover:underline">{r.stay.customerName} · {STAY[r.stay.status]}</Link> : <p className="mt-1 text-sm text-ink-3">Free tonight · {fmt.peso(r.rateCentavos)}</p>}
            </Sheet>
          ))}
        </div>
      )}
      <SectionTitle icon="calendar">Stays from today</SectionTitle>
      <Sheet>
        {d.upcoming.length === 0 ? <p className="p-4 text-sm text-ink-3">None booked.</p> : (
          <ul className="divide-y divide-rule">
            {d.upcoming.map((s) => (
              <li key={s.id} className="relative flex flex-wrap items-center gap-3 px-4 py-2 text-sm hover:bg-bench/40">
                <Link href={`/crm/hotel/stays/${s.id}`} className="min-w-0 flex-1 font-medium after:absolute after:inset-0">{s.number} · {s.customerName} · {s.room.name}</Link>
                <span className="text-ink-3">{fmt.dateLabel(s.arrivesOn)} → {fmt.dateLabel(s.leavesOn)}</span>
                <span className="rounded-full bg-bench px-2 py-0.5 text-meta">{STAY[s.status]}</span>
                <span className="w-28 text-right tabular-nums">{fmt.peso(s.balanceCentavos)} left</span>
              </li>
            ))}
          </ul>
        )}
      </Sheet>
    </>
  );
}

export async function StayPage({ params }: { params: Params }) {
  const { me, fmt, currency } = await ctx();
  if (!can(me, "rooms.view")) return <NoAccess what="the front desk" />;
  const s = await load<Stay>(`/hotel/stays/${enc((await params).id)}`);
  return (
    <>
      <PageHeader title={`${s.number} · ${s.customerName}`} actions={can(me, "rooms.edit") && <span className="flex gap-2">{s.next.map((to) => <StepButton key={to} label={STAY_STEP[to]} path={`/hotel/stays/${s.id}/move`} body={{ to }} primary={to !== "cancelled"} />)}</span>}>
        {STAY[s.status]} · {s.room.name} ({s.room.roomType}) · {fmt.dateLabel(s.arrivesOn)} to {fmt.dateLabel(s.leavesOn)}, {s.nights} night{s.nights === 1 ? "" : "s"}, {s.guests} guest{s.guests === 1 ? "" : "s"}
      </PageHeader>
      <BillCard doc={s} fmt={fmt} currency={currency} payPath={`/hotel/stays/${s.id}/payments`} canPay={can(me, "rooms.bill") && !["checked_out", "cancelled"].includes(s.status)} />
    </>
  );
}

// --- school --------------------------------------------------------------------------------------------------------

type Student = { id: string; number: string; name: string; level: string | null; guardian: string | null; phone: string | null; email: string | null; balanceCentavos?: number };
type Enrollment = Billed & { student: Student; term: string; program: string; status: string };

export async function StudentsPage({ searchParams }: { searchParams: Search }) {
  const { me, fmt } = await ctx();
  if (!can(me, "school.view")) return <NoAccess what="students" />;
  const q = one((await searchParams).q);
  const d = await load<{ items: Student[] }>(`/school/students?q=${enc(q)}`);
  return (
    <>
      <PageHeader title="Students" actions={can(me, "school.edit") && (
        <FormButton label="Add student" title="Add a student" path="/school/students" done="Student added" goTo="/crm/students/{id}"
          fields={[{ key: "name", label: "Name" }, { key: "level", label: "Level or grade", optional: true }, { key: "guardian", label: "Parent or guardian", optional: true },
            { key: "phone", label: "Phone", optional: true }, { key: "email", label: "Email", optional: true }]} />
      )}>
        Each student&apos;s enrollments, fees and what is still owed: their statement of account.
      </PageHeader>
      <form className="mb-3"><input name="q" defaultValue={q} placeholder="Find a student" className="h-9 w-72 rounded-md border border-rule-strong bg-sheet px-2 text-sm" /></form>
      <Sheet>
        {d.items.length === 0 ? <Empty icon="people" title="No students yet" source="Add students, then enroll them for a term." /> : (
          <ul className="divide-y divide-rule">
            {d.items.map((s) => (
              <li key={s.id} className="relative flex items-center gap-3 px-4 py-2 text-sm hover:bg-bench/40">
                <Link href={`/crm/students/${s.id}`} className="min-w-0 flex-1 font-medium after:absolute after:inset-0">{s.name}<span className="ml-2 text-meta font-normal text-ink-3">{s.number}{s.level ? ` · ${s.level}` : ""}</span></Link>
                <span className={`tabular-nums ${s.balanceCentavos ? "text-danger" : "text-ink-3"}`}>{s.balanceCentavos ? `${fmt.peso(s.balanceCentavos)} owed` : "Paid up"}</span>
              </li>
            ))}
          </ul>
        )}
      </Sheet>
    </>
  );
}

export async function StudentPage({ params }: { params: Params }) {
  const { me, fmt, currency } = await ctx();
  if (!can(me, "school.view")) return <NoAccess what="students" />;
  const s = await load<Student & { enrollments: Enrollment[] }>(`/school/students/${enc((await params).id)}`);
  const owed = s.enrollments.filter((e) => e.status === "enrolled").reduce((t, e) => t + e.balanceCentavos, 0);
  return (
    <>
      <PageHeader title={s.name} actions={can(me, "school.edit") && <EnrollButton studentId={s.id} />}>
        {s.number}{s.level ? ` · ${s.level}` : ""}{s.guardian ? ` · guardian ${s.guardian}` : ""}{s.phone ? ` · ${s.phone}` : ""} · statement of account: {fmt.peso(owed)} owed
      </PageHeader>
      <div className="space-y-4">
        {s.enrollments.length === 0 && <p className="text-sm text-ink-3">Not enrolled yet.</p>}
        {s.enrollments.map((e) => (
          <div key={e.id}>
            <SectionTitle icon="calendar">{e.term} · {e.program} · {e.number}{e.status === "withdrawn" ? " · withdrawn" : ""}</SectionTitle>
            <BillCard doc={e} fmt={fmt} currency={currency} payPath={`/school/enrollments/${e.id}/payments`} canPay={can(me, "school.bill") && e.status === "enrolled"} />
            {can(me, "school.edit") && e.status === "enrolled" && <div className="mt-2"><StepButton label="Withdraw" path={`/school/enrollments/${e.id}/withdraw`} confirm="Withdraw the student from this term? Payments stay." /></div>}
          </div>
        ))}
      </div>
    </>
  );
}

// --- projects ------------------------------------------------------------------------------------------------------

type Project = { id: string; number: string; clientName: string; name: string; billing: "hourly" | "retainer" | "fixed"; rateCentavos: number; status: string; unbilledMinutes: number; billedCentavos: number; paidCentavos: number };
type ProjectBill = Billed & { billedOn: string };
const BILLING: Record<string, string> = { hourly: "By the hour", retainer: "Monthly retainer", fixed: "Fixed fee" };

export async function ProjectsPage({ searchParams }: { searchParams: Search }) {
  const { me, fmt } = await ctx();
  if (!can(me, "projects.view")) return <NoAccess what="projects" />;
  const show = one((await searchParams).show) || "active";
  const d = await load<{ items: Project[] }>(`/projects?status=${enc(show)}`);
  return (
    <>
      <PageHeader title="Projects" tools={<ToggleLinks current={show} options={[["active", "Active"], ["done", "Done"], ["all", "All"]].map(([value, label]) => ({ value, label, href: `/crm/projects?show=${value}` }))} />}
        actions={can(me, "projects.edit") && (
          <FormButton label="New project" title="New project" path="/projects" done="Project added" goTo="/crm/projects/{id}"
            fields={[{ key: "clientName", label: "Client" }, { key: "name", label: "Project" },
              { key: "billing", label: "Billed", type: "select", options: [["hourly", "By the hour"], ["retainer", "Monthly retainer"], ["fixed", "Fixed fee"]] },
              { key: "rateCentavos", label: "Rate an hour, retainer a month, or the fee", type: "money" }]} />
        )}>
        Time logged on each project, and its bills: the hours not yet billed, a month&apos;s retainer, or the fixed fee.
      </PageHeader>
      <Sheet>
        {d.items.length === 0 ? <Empty icon="lists" title="No projects here" source="Projects for clients, billed by the hour, retainer or fixed fee." /> : (
          <ul className="divide-y divide-rule">
            {d.items.map((p) => (
              <li key={p.id} className="relative flex flex-wrap items-center gap-3 px-4 py-2 text-sm hover:bg-bench/40">
                <Link href={`/crm/projects/${p.id}`} className="min-w-0 flex-1 font-medium after:absolute after:inset-0">{p.name}<span className="ml-2 text-meta font-normal text-ink-3">{p.number} · {p.clientName} · {BILLING[p.billing]}</span></Link>
                {p.unbilledMinutes > 0 && <span className="text-meta text-ink-3">{(p.unbilledMinutes / 60).toFixed(1)} h unbilled</span>}
                <span className="w-40 text-right tabular-nums">{fmt.peso(p.billedCentavos)} billed</span>
              </li>
            ))}
          </ul>
        )}
      </Sheet>
    </>
  );
}

export async function ProjectPage({ params }: { params: Params }) {
  const { me, fmt, currency } = await ctx();
  if (!can(me, "projects.view")) return <NoAccess what="projects" />;
  const p = await load<Project & { time: { id: string; person: string; workedOn: string; minutes: number; note: string | null; billed: boolean }[]; bills: ProjectBill[] }>(`/projects/${enc((await params).id)}`);
  const today = new Date().toISOString().slice(0, 10);
  return (
    <>
      <PageHeader title={`${p.name} · ${p.clientName}`} actions={<span className="flex gap-2">
        {can(me, "projects.time") && p.status === "active" && p.billing === "hourly" && (
          <FormButton label="Log time" title="Log time" path={`/projects/${p.id}/time`} primary={false} done="Time logged"
            fields={[{ key: "workedOn", label: "Day", type: "date", initial: today }, { key: "minutes", label: "Minutes", type: "number", initial: "60" }, { key: "note", label: "What was done", optional: true }]} />
        )}
        {can(me, "projects.bill") && (p.billing === "fixed"
          ? <FormButton label="Bill part of the fee" title="Bill the client" path={`/projects/${p.id}/bills`} done="Bill made" fields={[{ key: "amountCentavos", label: "Amount", type: "money", initial: ((p.rateCentavos - p.billedCentavos) / 100).toFixed(2) }]} />
          : <StepButton label={p.billing === "hourly" ? "Bill unbilled hours" : "Bill this month's retainer"} path={`/projects/${p.id}/bills`} primary />)}
      </span>}>
        {p.number} · {BILLING[p.billing]} at {fmt.peso(p.rateCentavos)} · billed {fmt.peso(p.billedCentavos)}, paid {fmt.peso(p.paidCentavos)}
      </PageHeader>
      <div className="grid gap-5 xl:grid-cols-2">
        <div>
          <SectionTitle icon="calendar">Time</SectionTitle>
          <Sheet>
            {p.time.length === 0 ? <p className="p-4 text-sm text-ink-3">No time logged.</p> : (
              <ul className="divide-y divide-rule text-sm">
                {p.time.map((t) => <li key={t.id} className="flex justify-between gap-3 px-4 py-2"><span>{fmt.dateLabel(t.workedOn)} · {t.person}{t.note ? ` · ${t.note}` : ""}</span><span className="tabular-nums">{(t.minutes / 60).toFixed(2)} h{t.billed ? " · billed" : ""}</span></li>)}
              </ul>
            )}
          </Sheet>
        </div>
        <div className="space-y-3">
          <SectionTitle icon="letters">Bills</SectionTitle>
          {p.bills.length === 0 && <p className="text-sm text-ink-3">No bills yet.</p>}
          {p.bills.map((b) => (
            <div key={b.id}>
              <p className="mb-1 text-sm font-semibold">{b.number} · {fmt.dateLabel(b.billedOn)}</p>
              <BillCard doc={b} fmt={fmt} currency={currency} payPath={`/projects/bills/${b.id}/payments`} canPay={can(me, "projects.bill")} />
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

// --- loans ---------------------------------------------------------------------------------------------------------

type Row = { no: number; dueOn: string; principalCentavos: number; interestCentavos: number; paidPrincipalCentavos: number; paidInterestCentavos: number };
type Loan = { id: string; number: string; borrower: string; phone: string | null; principalCentavos: number; monthlyRateBp: number; termMonths: number; method: string; status: string;
  releasedOn: string | null; schedule: Row[]; preview: Row[] | null; payments: Payment[]; paidPrincipalCentavos: number; paidInterestCentavos: number; owedCentavos: number; overdueCentavos?: number };
const LOAN: Record<string, string> = { applied: "Applied", released: "Released", closed: "Paid off", cancelled: "Cancelled" };

export async function LoansPage({ searchParams }: { searchParams: Search }) {
  const { me, fmt } = await ctx();
  if (!can(me, "loans.view")) return <NoAccess what="loans" />;
  const show = one((await searchParams).show) || "open";
  const d = await load<{ items: Loan[] }>(`/loans?status=${enc(show)}`);
  return (
    <>
      <PageHeader title="Loans" tools={<ToggleLinks current={show} options={[["open", "Open"], ["closed", "Paid off"], ["all", "All"]].map(([value, label]) => ({ value, label, href: `/crm/loans?show=${value}` }))} />}
        actions={can(me, "loans.edit") && (
          <FormButton label="New loan" title="New loan application" path="/loans" done="Loan application saved" goTo="/crm/loans/{id}"
            fields={[{ key: "borrower", label: "Borrower" }, { key: "phone", label: "Phone", optional: true }, { key: "principalCentavos", label: "Amount", type: "money" },
              { key: "monthlyRateBp", label: "Interest a month (basis points: 250 = 2.5%)", type: "number", initial: "250" }, { key: "termMonths", label: "Months", type: "number", initial: "12" },
              { key: "method", label: "Interest", type: "select", options: [["diminishing", "Diminishing balance"], ["flat", "Flat (add-on)"]] }]} />
        )}>
        Loans and what each borrower owes, with what is overdue. Payments go to interest first, then principal; Finance books releases and collections.
      </PageHeader>
      <Sheet>
        {d.items.length === 0 ? <Empty icon="money" title="No loans here" source="Loan applications, released loans and their collections." /> : (
          <ul className="divide-y divide-rule">
            {d.items.map((n) => (
              <li key={n.id} className="relative flex flex-wrap items-center gap-3 px-4 py-2 text-sm hover:bg-bench/40">
                <Link href={`/crm/loans/${n.id}`} className="min-w-0 flex-1 font-medium after:absolute after:inset-0">{n.number} · {n.borrower}<span className="ml-2 text-meta font-normal text-ink-3">{fmt.peso(n.principalCentavos)} over {n.termMonths} months</span></Link>
                <span className="rounded-full bg-bench px-2 py-0.5 text-meta">{LOAN[n.status]}</span>
                {(n.overdueCentavos ?? 0) > 0 && <span className="text-danger tabular-nums">{fmt.peso(n.overdueCentavos!)} overdue</span>}
                <span className="w-36 text-right tabular-nums">{fmt.peso(n.owedCentavos)} owed</span>
              </li>
            ))}
          </ul>
        )}
      </Sheet>
    </>
  );
}

export async function LoanPage({ params }: { params: Params }) {
  const { me, fmt, currency } = await ctx();
  if (!can(me, "loans.view")) return <NoAccess what="loans" />;
  const n = await load<Loan>(`/loans/${enc((await params).id)}`);
  const rows = n.schedule.length ? n.schedule : n.preview ?? [];
  return (
    <>
      <PageHeader title={`${n.number} · ${n.borrower}`} actions={<span className="flex gap-2">
        {n.status === "applied" && can(me, "loans.release") && (
          <FormButton label="Release" title="Release the loan" path={`/loans/${n.id}/release`} done="Released. Finance books it."
            fields={[{ key: "method", label: "Released by", type: "select", options: [["cash", "Cash"], ["bank", "Bank transfer"], ["ewallet", "E-wallet"]] }]} />
        )}
        {n.status === "applied" && can(me, "loans.edit") && <StepButton label="Cancel" path={`/loans/${n.id}/cancel`} confirm="Cancel this loan application?" />}
        {n.status === "released" && can(me, "loans.collect") && <PayButton path={`/loans/${n.id}/payments`} balance={n.owedCentavos} currency={currency} label="Record payment" />}
      </span>}>
        {LOAN[n.status]} · {fmt.peso(n.principalCentavos)} at {(n.monthlyRateBp / 100).toFixed(2)}% a month ({n.method === "flat" ? "flat" : "diminishing balance"}) over {n.termMonths} months
        {n.releasedOn ? ` · released ${fmt.dateLabel(n.releasedOn)}` : ""} · {fmt.peso(n.owedCentavos)} owed
      </PageHeader>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <Sheet>
          <div className="px-4 pt-3"><SectionTitle icon="calendar">{n.schedule.length ? "Schedule" : "Schedule if released today"}</SectionTitle></div>
          <table className="w-full text-sm">
            <thead><tr className="border-b border-rule text-left text-meta text-ink-3"><th className="px-4 py-2">#</th><th>Due</th><th className="text-right">Principal</th><th className="text-right">Interest</th><th className="px-4 text-right">Paid</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.no} className="border-b border-rule">
                  <td className="px-4 py-1.5">{r.no}</td><td>{fmt.dateLabel(r.dueOn)}</td>
                  <td className="text-right tabular-nums">{fmt.peso(r.principalCentavos)}</td><td className="text-right tabular-nums">{fmt.peso(r.interestCentavos)}</td>
                  <td className="px-4 text-right tabular-nums">{fmt.peso(r.paidPrincipalCentavos + r.paidInterestCentavos)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Sheet>
        <Sheet className="p-4"><SectionTitle icon="money">Payments</SectionTitle><Payments items={n.payments} fmt={fmt} /></Sheet>
      </div>
    </>
  );
}
