"use server";

import { revalidatePath } from "next/cache";
import type { ServiceInfo } from "@/src/modules/console/actions/services";
import { accountSend } from "@/src/kit/lib/account";
import { attempt, type Result } from "@/src/kit/lib/result";
import type { Administrators, Business, CompanyProfile } from "./types";

// A company administrator's changes to their own company, on Ovio Platform
// (/identity/company, feature plan step 5).

const enc = encodeURIComponent;
const refresh = () => revalidatePath("/platform", "layout");

export async function changeCompany(
  change: Partial<Pick<CompanyProfile, "name" | "contactEmail" | "timezone" | "currency" | "locale" | "legalName" | "address" | "tin" | "phone" | "documentFooter" | "logo">>,
): Promise<Result<{ company: CompanyProfile }>> {
  return attempt(async () => {
    const saved = await accountSend<{ company: CompanyProfile }>("PATCH", "/identity/company", change);
    refresh();
    return saved;
  });
}

export async function saveOwnService(key: string, values: Record<string, string>, enabled?: boolean): Promise<Result<ServiceInfo>> {
  return attempt(async () => {
    const saved = await accountSend<ServiceInfo>("PUT", `/identity/company/services/${enc(key)}`, { values, enabled });
    refresh();
    return saved;
  });
}

export async function checkOwnService(key: string): Promise<Result<ServiceInfo>> {
  return attempt(async () => {
    const checked = await accountSend<ServiceInfo>("POST", `/identity/company/services/${enc(key)}/check`, {});
    refresh();
    return checked;
  });
}

export async function signPersonOut(id: string): Promise<Result<{ ended: number }>> {
  return attempt(async () => {
    const r = await accountSend<{ ended: number }>("POST", `/identity/company/security/people/${enc(id)}/sign-out`, {});
    refresh();
    return r;
  });
}

/** Makes someone a company administrator, or stops them being one (2026-10-30). */
export async function setAdministrator(id: string, on: boolean): Promise<Result<Administrators>> {
  return attempt(async () => {
    const r = await accountSend<Administrators>("PUT", `/identity/company/administrators/${enc(id)}`, { on });
    refresh();
    return r;
  });
}

/** Pick another kind of business (its switches start again from it) and/or switch single features (2026-12-04). */
export async function saveBusiness(change: { kind?: string; features?: Record<string, boolean> }): Promise<Result<Business>> {
  return attempt(async () => {
    const saved = await accountSend<Business>("PUT", "/identity/company/business", change);
    // The whole app: the one menu follows the switches.
    revalidatePath("/", "layout");
    return saved;
  });
}
