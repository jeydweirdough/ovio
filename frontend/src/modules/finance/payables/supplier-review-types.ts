export type SupplierReviewRow = {
  id: string; name: string; origin: "local" | "foreign" | null; withholding: string | null;
  taxDefaultsConfirmed: boolean; isActive: boolean; version: string;
  companyName: string | null; email: string | null; phone: string | null; owedCentavos: number;
  tin: string | null; branchCode: string | null;
};
export type SupplierReviewList = {
  items: SupplierReviewRow[]; total: number; page: number; pages: number; pageSize: number;
  withholding: { code: string; name: string; rateBp: number }[];
  canAdd: boolean; canEdit: boolean; canDeactivate: boolean;
};
export type SupplierReviewChange = { id: string; version: string; origin?: "local" | "foreign"; withholding?: string | null };
