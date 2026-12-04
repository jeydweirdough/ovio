// Service work (2026-12-04): what the CRM's /appointments and /job-orders answer.

export type Person = { id: string; name: string };

export type Appointment = {
  id: string; number: string; companyId: string | null; customerName: string; phone: string | null; service: string; with: Person | null;
  startsAt: string; minutes: number; status: "booked" | "arrived" | "done" | "no_show" | "cancelled"; notes: string | null; jobId: string | null; createdBy: string;
};

export type JobLine = { description: string; kind: "labour" | "part" | "service"; quantity: number; unitPriceCentavos: number };
export type JobPayment = { no: number; on: string; method: "cash" | "card" | "ewallet" | "bank"; amountCentavos: number; reference: string | null; by: string };

export type JobOrder = {
  id: string; number: string; companyId: string | null; customerName: string; phone: string | null; subject: string; problem: string | null;
  status: "received" | "in_progress" | "ready" | "released" | "cancelled"; assigned: Person | null; promisedOn: string | null;
  lines: JobLine[]; totalCentavos: number; payments: JobPayment[]; paidCentavos: number; balanceCentavos: number; appointmentId: string | null;
  releasedAt: string | null; next: string[]; createdBy: string; createdAt: string;
};

export const APPOINTMENT_STATUS: Record<Appointment["status"], string> = { booked: "Booked", arrived: "Arrived", done: "Done", no_show: "No-show", cancelled: "Cancelled" };
export const JOB_STATUS: Record<JobOrder["status"], string> = { received: "Received", in_progress: "In progress", ready: "Ready for release", released: "Released", cancelled: "Cancelled" };
export const METHODS: Record<JobPayment["method"], string> = { cash: "Cash", card: "Card", ewallet: "E-wallet", bank: "Bank transfer" };
