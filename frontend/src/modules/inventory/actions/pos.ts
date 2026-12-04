"use server";

import { refresh } from "next/cache";
import { api, enc } from "@/src/modules/inventory/lib/api";
import { attempt, type Result } from "@/src/kit/lib/result";
import type { PosItem, PosSale, PosShift } from "@/src/modules/inventory/lib/pos-types";

// The counter (point of sale, 2026-12-04). The API checks every rule (an open shift, enough stock, enough cash).

export async function openShift(warehouseId: string, openingCashCentavos: number): Promise<Result<PosShift>> {
  return attempt(async () => {
    const out = await api.post<PosShift>("/inventory/pos/shifts", { warehouseId, openingCashCentavos });
    refresh();
    return out;
  });
}

export async function findItems(warehouseId: string, q: string): Promise<Result<PosItem[]>> {
  return attempt(async () => (await api.get<{ items: PosItem[] }>(`/inventory/pos/items?warehouse=${enc(warehouseId)}&q=${enc(q)}`)).items);
}

export type SaleInput = {
  shiftId: string; clientId: string; lines: { productId: string; quantity: number; discountCentavos: number }[];
  paymentMethod: "cash" | "card" | "ewallet"; tenderedCentavos: number; paymentRef: string | null; customerName: string | null; customerTin: string | null;
};

export async function ringUp(input: SaleInput): Promise<Result<PosSale>> {
  return attempt(async () => api.post<PosSale>("/inventory/pos/sales", input));
}

export async function voidSale(id: string, reason: string): Promise<Result<PosSale>> {
  return attempt(async () => {
    const out = await api.post<PosSale>(`/inventory/pos/sales/${enc(id)}/void`, { reason });
    refresh();
    return out;
  });
}

export async function closeShift(id: string, countedCashCentavos: number, note: string | null): Promise<Result<PosShift>> {
  return attempt(async () => {
    const out = await api.post<PosShift>(`/inventory/pos/shifts/${enc(id)}/close`, { countedCashCentavos, note });
    refresh();
    return out;
  });
}
