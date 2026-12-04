import { load } from "@/src/modules/inventory/lib/api";
import { NoAccess } from "@/src/modules/inventory/components/ui";
import { PosRegister } from "@/src/modules/inventory/components/pos";
import { context, type Params, type Search } from "@/src/modules/inventory/lib/page";
import type { PosSale, Register } from "@/src/modules/inventory/lib/pos-types";
import { LetterheadBlock, loadLetterhead } from "@/src/kit/print/letterhead";
import { PrintButton } from "@/src/modules/inventory/components/print-button";
import { PageHeader } from "@/src/kit/ui/sheet";

// The counter (point of sale, 2026-12-04, owner: finish the Retail store kind): the register and the receipt.

const one = (v: string | string[] | undefined) => (typeof v === "string" ? v : "");

export async function PosPage({ searchParams }: { searchParams: Search }) {
  const { me, may } = await context();
  if (!may("pos.view")) return <NoAccess what="the point of sale" />;
  const warehouse = one((await searchParams).warehouse);
  const data = await load<Register>(`/inventory/pos${warehouse ? `?warehouse=${encodeURIComponent(warehouse)}` : ""}`);
  return (
    <>
      <PageHeader title="Point of sale">Ring up sales at the counter. Items leave stock as they&apos;re sold; Finance books the shift when it closes.</PageHeader>
      <PosRegister data={data} currency={me.org?.currency ?? "PHP"} />
    </>
  );
}

export async function PosReceiptPrint({ params, searchParams }: { params: Params<{ id: string }>; searchParams: Search }) {
  const [{ id }, s] = await Promise.all([params, searchParams]);
  const { me, fmt, may, at } = await context();
  if (!may("pos.view")) return <NoAccess what="the point of sale" />;
  const [sale, head] = await Promise.all([load<PosSale>(`/inventory/pos/sales/${encodeURIComponent(id)}`), loadLetterhead()]);
  return (
    <div className="min-h-screen bg-bench print:bg-white">
      <div className="flex justify-end px-6 py-3 print:hidden"><PrintButton auto={s.auto === "1"} /></div>
      <article className="mx-auto w-[80mm] bg-white p-4 font-mono text-[9pt] text-black shadow print:shadow-none">
        <div className="text-center"><LetterheadBlock head={head} fallbackName={me.org?.name ?? ""} /></div>
        <p className="mt-2 text-center font-semibold">{sale.status === "voided" ? "VOIDED SALE" : "SALES RECEIPT"}</p>
        <p>No. {sale.number}</p>
        <p>{at(sale.soldAt)} · {sale.warehouse.name}</p>
        <p>Cashier: {sale.cashier}</p>
        {sale.customerName && <p>Customer: {sale.customerName}{sale.customerTin ? ` · TIN ${sale.customerTin}` : ""}</p>}
        <hr className="my-2 border-dashed border-black" />
        {sale.lines.map((l) => (
          <div key={l.productId + l.sku} className="mb-1">
            <p>{l.name}</p>
            <p className="flex justify-between"><span>{l.quantity} × {fmt.peso(l.unitPriceCentavos)}{l.discountCentavos ? ` less ${fmt.peso(l.discountCentavos)}` : ""}</span><span>{fmt.peso(l.totalCentavos)}</span></p>
          </div>
        ))}
        <hr className="my-2 border-dashed border-black" />
        <p className="flex justify-between font-semibold"><span>TOTAL</span><span>{fmt.peso(sale.totalCentavos)}</span></p>
        <p className="flex justify-between"><span>VAT included</span><span>{fmt.peso(sale.vatCentavos)}</span></p>
        <p className="flex justify-between"><span>{sale.paymentLabel}{sale.paymentRef ? ` (${sale.paymentRef})` : ""}</span><span>{fmt.peso(sale.tenderedCentavos)}</span></p>
        {sale.paymentMethod === "cash" && <p className="flex justify-between"><span>Change</span><span>{fmt.peso(sale.changeCentavos)}</span></p>}
        {sale.status === "voided" && <p className="mt-2">Voided by {sale.voidedBy}: {sale.voidReason}</p>}
        <p className="mt-3 text-center">Thank you!</p>
      </article>
    </div>
  );
}
