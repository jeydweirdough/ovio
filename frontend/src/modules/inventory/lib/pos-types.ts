// The counter (point of sale, 2026-12-04): what Inventory's /inventory/pos answers.

export type PosItem = { id: string; sku: string; name: string; barcode: string | null; unit: string; priceCentavos: number; taxRateBp: number; taxInclusive: boolean; service: boolean; available: number | null };

export type PosTotals = {
  byMethod: Record<"cash" | "card" | "ewallet", { count: number; totalCentavos: number }>;
  salesCount: number; totalCentavos: number; vatCentavos: number; netCentavos: number; costCentavos: number; voided: number; expectedCashCentavos: number;
};

export type PosShift = {
  id: string; number: string; status: "open" | "closed"; warehouse: { id: string; name: string }; openedBy: string; openedAt: string; openingCashCentavos: number;
  closedBy: string | null; closedAt: string | null; expectedCashCentavos: number | null; countedCashCentavos: number | null; note: string | null; totals: PosTotals;
};

export type PosSale = {
  id: string; number: string; status: "completed" | "voided"; soldAt: string; cashier: string; shiftId: string; warehouse: { id: string; name: string };
  customerName: string | null; customerTin: string | null; grossCentavos: number; discountCentavos: number; vatCentavos: number; totalCentavos: number;
  paymentMethod: "cash" | "card" | "ewallet"; paymentLabel: string; paymentRef: string | null; tenderedCentavos: number; changeCentavos: number;
  voidReason: string | null; voidedBy: string | null; voidedAt: string | null;
  lines: { productId: string; sku: string; name: string; quantity: number; unitPriceCentavos: number; discountCentavos: number; vatCentavos: number; totalCentavos: number }[];
};

export type Register = {
  stores: { id: string; name: string }[]; warehouseId: string | null; shift: PosShift | null; sales: PosSale[];
  can: { sell: boolean; void: boolean; close: boolean };
};
