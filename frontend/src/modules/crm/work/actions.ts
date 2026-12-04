"use server";

import { refresh } from "next/cache";
import { api, enc } from "@/src/kit/lib/api";
import { attempt, type Result } from "@/src/kit/lib/result";
import type { Appointment, JobOrder } from "./types";

// Service work (2026-12-04). The CRM's API checks every rule (no double booking, paid before release).

const done = <T,>(out: T) => {
  refresh();
  return out;
};

export async function saveAppointment(id: string | null, input: Record<string, unknown>): Promise<Result<Appointment>> {
  return attempt(async () => done(id ? await api.put<Appointment>(`/appointments/${enc(id)}`, input) : await api.post<Appointment>("/appointments", input)));
}

export async function setAppointmentStatus(id: string, status: string): Promise<Result<Appointment>> {
  return attempt(async () => done(await api.post<Appointment>(`/appointments/${enc(id)}/status`, { status })));
}

export async function saveJob(id: string | null, input: Record<string, unknown>): Promise<Result<JobOrder>> {
  return attempt(async () => done(id ? await api.put<JobOrder>(`/job-orders/${enc(id)}`, input) : await api.post<JobOrder>("/job-orders", input)));
}

export async function moveJob(id: string, to: string): Promise<Result<JobOrder>> {
  return attempt(async () => done(await api.post<JobOrder>(`/job-orders/${enc(id)}/move`, { to })));
}

export async function payJob(id: string, input: Record<string, unknown>): Promise<Result<JobOrder>> {
  return attempt(async () => done(await api.post<JobOrder>(`/job-orders/${enc(id)}/payments`, input)));
}
