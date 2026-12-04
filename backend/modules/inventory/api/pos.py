"""The counter (point of sale): shifts, sales and receipts (services/pos.py). Switched on by the company's
"Point of sale" feature (the Retail store and Food and beverage kinds start with it)."""
from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import Field
from sqlalchemy import or_, select, func

from modules.inventory.services import pos
from modules.inventory.auth.access import allowed
from modules.inventory.api.shared import Api, found, iso
from modules.inventory.data.audit import audit
from modules.inventory.auth.deps import DB, needs_feature
from modules.inventory.data.models import PosSale, PosShift, Product, Warehouse
from modules.inventory.services.stock import available, conflict

router = APIRouter(prefix="/inventory/pos", tags=["point of sale"], dependencies=[needs_feature("pos")])


def shift_out(db, s: PosShift) -> dict:
    return {"id": s.id, "number": s.number, "status": s.status, "warehouse": {"id": s.warehouse.id, "name": s.warehouse.name},
            "openedBy": s.opened_by, "openedAt": iso(s.opened_at), "openingCashCentavos": s.opening_cash,
            "closedBy": s.closed_by, "closedAt": iso(s.closed_at), "expectedCashCentavos": s.expected_cash, "countedCashCentavos": s.counted_cash,
            "note": s.note, "totals": pos.totals(db, s)}


def sale_out(s: PosSale) -> dict:
    return {"id": s.id, "number": s.number, "status": s.status, "soldAt": iso(s.sold_at), "cashier": s.cashier, "shiftId": s.shift_id,
            "warehouse": {"id": s.warehouse.id, "name": s.warehouse.name}, "customerName": s.customer_name, "customerTin": s.customer_tin,
            "grossCentavos": s.gross_centavos, "discountCentavos": s.discount_centavos, "vatCentavos": s.vat_centavos,
            "totalCentavos": s.total_centavos, "paymentMethod": s.payment_method, "paymentLabel": pos.METHODS[s.payment_method],
            "paymentRef": s.payment_ref, "tenderedCentavos": s.tendered_centavos, "changeCentavos": s.change_centavos,
            "voidReason": s.void_reason, "voidedBy": s.voided_by, "voidedAt": iso(s.voided_at),
            "lines": [{"productId": ln.product_id, "sku": ln.sku, "name": ln.name, "quantity": ln.quantity, "unitPriceCentavos": ln.unit_price,
                       "discountCentavos": ln.discount_centavos, "vatCentavos": ln.vat_centavos, "totalCentavos": ln.total_centavos} for ln in s.lines]}


@router.get("")
def register(access: allowed("pos.view"), db: DB, warehouse: str | None = Query(None, max_length=36)) -> dict:
    """The register: the stores (warehouses), the shift open on the chosen one, and its sales so far."""
    stores = list(db.scalars(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.name)))
    chosen = next((w for w in stores if w.id == warehouse), stores[0] if len(stores) == 1 else None)
    shift = pos.open_shift(db, chosen.id) if chosen else None
    sales = list(db.scalars(select(PosSale).where(PosSale.shift_id == shift.id).order_by(PosSale.sold_at.desc()).limit(50))) if shift else []
    return {"stores": [{"id": w.id, "name": w.name} for w in stores], "warehouseId": chosen.id if chosen else None,
            "shift": shift_out(db, shift) if shift else None, "sales": [sale_out(s) for s in sales],
            "can": {"sell": access.can("pos.sell"), "void": access.can("pos.void"), "close": access.can("pos.close")}}


@router.get("/items")
def items(_: allowed("pos.view"), db: DB, warehouse: str = Query(..., max_length=36), q: str = Query("", max_length=80)) -> dict:
    """Items to ring up, by name, SKU or barcode (an exact barcode or SKU first)."""
    query = select(Product).where(Product.status == "active", Product.product_type.in_(pos.SELLABLE), Product.selling_price > 0)
    term = q.strip()
    if term:
        like = f"%{term.lower()}%"
        query = query.where(or_(func.lower(Product.name).like(like), func.lower(Product.sku).like(like), Product.barcode == term))
    rows = list(db.scalars(query.order_by(Product.name).limit(40)))
    rows.sort(key=lambda p: 0 if term and (p.barcode == term or p.sku.lower() == term.lower()) else 1)
    return {"items": [{"id": p.id, "sku": p.sku, "name": p.name, "barcode": p.barcode, "unit": p.unit_code, "priceCentavos": p.selling_price,
                       "taxRateBp": p.tax_rate_bp or 0, "taxInclusive": p.tax_inclusive, "service": p.product_type == "service",
                       "available": None if p.product_type == "service" else max(available(db, p.id, warehouse), 0)} for p in rows]}


class ShiftIn(Api):
    warehouse_id: str = Field(max_length=36)
    opening_cash_centavos: int = Field(0, ge=0, le=100_000_000_00)


@router.post("/shifts", status_code=201)
def open_shift(access: allowed("pos.sell"), db: DB, body: ShiftIn) -> dict:
    w = found(db, Warehouse, body.warehouse_id, "store")
    if not w.is_active:
        raise conflict("This store is switched off.")
    s = pos.start(db, access.user, w, body.opening_cash_centavos)
    audit(db, access.user, "pos.shift_opened", target=f"{s.number} · {w.name}", target_type="pos_shift", target_id=s.id)
    db.commit()
    return shift_out(db, s)


class LineIn(Api):
    product_id: str = Field(max_length=36)
    quantity: int = Field(ge=1, le=100_000)
    discount_centavos: int = Field(0, ge=0)


class SaleIn(Api):
    shift_id: str = Field(max_length=36)
    client_id: str | None = Field(None, max_length=36)
    lines: list[LineIn] = Field(min_length=1, max_length=200)
    payment_method: Literal["cash", "card", "ewallet"] = "cash"
    tendered_centavos: int = Field(0, ge=0, le=100_000_000_00)
    payment_ref: str | None = Field(None, max_length=60)
    customer_name: str | None = Field(None, max_length=160)
    customer_tin: str | None = Field(None, max_length=20)


@router.post("/sales", status_code=201)
def ring_up(access: allowed("pos.sell"), db: DB, body: SaleIn) -> dict:
    shift = found(db, PosShift, body.shift_id, "shift")
    sale = pos.sell(db, access.user, shift, [ln.model_dump(by_alias=True) for ln in body.lines], method=body.payment_method,
                    tendered=body.tendered_centavos, payment_ref=body.payment_ref, customer_name=body.customer_name,
                    customer_tin=body.customer_tin, client_id=body.client_id)
    audit(db, access.user, "pos.sold", target=f"{sale.number} · {sale.total_centavos / 100:,.2f}", target_type="pos_sale", target_id=sale.id)
    db.commit()
    return sale_out(sale)


@router.get("/sales")
def sales(_: allowed("pos.view"), db: DB, shift: str | None = Query(None, max_length=36), q: str = Query("", max_length=60),
          limit: int = Query(50, ge=1, le=200)) -> dict:
    query = select(PosSale)
    if shift:
        query = query.where(PosSale.shift_id == shift)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(PosSale.number).like(like), func.lower(func.coalesce(PosSale.customer_name, "")).like(like)))
    return {"items": [sale_out(s) for s in db.scalars(query.order_by(PosSale.sold_at.desc()).limit(limit))]}


@router.get("/sales/{sale_id}")
def read_sale(_: allowed("pos.view"), db: DB, sale_id: str) -> dict:
    return sale_out(found(db, PosSale, sale_id, "sale"))


class VoidIn(Api):
    reason: str = Field(min_length=3, max_length=300)


@router.post("/sales/{sale_id}/void")
def void_sale(access: allowed("pos.void"), db: DB, sale_id: str, body: VoidIn) -> dict:
    sale = found(db, PosSale, sale_id, "sale")
    pos.void(db, access.user, sale, body.reason.strip())
    audit(db, access.user, "pos.voided", target=sale.number, target_type="pos_sale", target_id=sale.id)
    db.commit()
    return sale_out(sale)


@router.get("/shifts")
def shifts(_: allowed("pos.view"), db: DB, limit: int = Query(30, ge=1, le=100)) -> dict:
    return {"items": [shift_out(db, s) for s in db.scalars(select(PosShift).order_by(PosShift.opened_at.desc()).limit(limit))]}


@router.get("/shifts/{shift_id}")
def read_shift(_: allowed("pos.view"), db: DB, shift_id: str) -> dict:
    return shift_out(db, found(db, PosShift, shift_id, "shift"))


class CloseIn(Api):
    counted_cash_centavos: int = Field(ge=0, le=100_000_000_00)
    note: str | None = Field(None, max_length=300)


@router.post("/shifts/{shift_id}/close")
def close_shift(access: allowed("pos.close"), db: DB, shift_id: str, body: CloseIn, request: Request) -> dict:
    shift = found(db, PosShift, shift_id, "shift")
    pos.close(db, access.user, shift, body.counted_cash_centavos, body.note, getattr(request.state, "company", None))
    audit(db, access.user, "pos.shift_closed", target=shift.number, target_type="pos_shift", target_id=shift.id)
    db.commit()
    return shift_out(db, shift)


# --- a restaurant's table orders and the kitchen (the "tables" feature) --------------------------------------------

from modules.inventory.auth.deps import needs_feature as _needs  # noqa: E402
from modules.inventory.data.models import PosTab  # noqa: E402

tables = APIRouter(prefix="/inventory/pos", tags=["tables"], dependencies=[needs_feature("pos"), _needs("tables")])


def tab_out(db, t: PosTab) -> dict:
    prices = {p.id: p.selling_price for p in db.scalars(select(Product).where(Product.id.in_({x["productId"] for x in t.lines})))} if t.lines else {}
    return {"id": t.id, "shiftId": t.shift_id, "tableName": t.table_name, "guests": t.guests, "status": t.status, "lines": t.lines, "saleId": t.sale_id,
            "openedBy": t.opened_by, "openedAt": iso(t.opened_at), "totalCentavos": sum(prices.get(x["productId"], 0) * x["quantity"] for x in t.lines)}


@tables.get("/tabs")
def open_tabs(_: allowed("pos.view"), db: DB, shift: str = Query(..., max_length=36)) -> dict:
    return {"items": [tab_out(db, t) for t in db.scalars(select(PosTab).where(PosTab.shift_id == shift, PosTab.status == "open").order_by(PosTab.table_name))]}


class TabIn(Api):
    shift_id: str = Field(max_length=36)
    table_name: str = Field(min_length=1, max_length=40)
    guests: int = Field(1, ge=1, le=100)


@tables.post("/tabs", status_code=201)
def start_tab(access: allowed("pos.sell"), db: DB, body: TabIn) -> dict:
    t = pos.open_tab(db, access.user, found(db, PosShift, body.shift_id, "shift"), body.table_name.strip(), body.guests)
    db.commit()
    return tab_out(db, t)


class OrderLineIn(Api):
    product_id: str = Field(max_length=36)
    quantity: int = Field(ge=1, le=1000)
    note: str | None = Field(None, max_length=120)


class OrderIn(Api):
    items: list[OrderLineIn] = Field(min_length=1, max_length=100)


@tables.post("/tabs/{tab_id}/order")
def order_more(access: allowed("pos.sell"), db: DB, tab_id: str, body: OrderIn) -> dict:
    t = found(db, PosTab, tab_id, "table order")
    pos.add_to_tab(db, t, [x.model_dump(by_alias=True) for x in body.items])
    db.commit()
    return tab_out(db, t)


@tables.get("/kitchen")
def kitchen(_: allowed("pos.view"), db: DB, warehouse: str = Query(..., max_length=36)) -> dict:
    shift = pos.open_shift(db, warehouse)
    tabs = list(db.scalars(select(PosTab).where(PosTab.shift_id == shift.id, PosTab.status == "open"))) if shift else []
    tickets = [{"tabId": t.id, "tableName": t.table_name, **x} for t in tabs for x in t.lines if x["kitchen"] != "served"]
    return {"items": sorted(tickets, key=lambda x: x["sentAt"])}


class KitchenIn(Api):
    to: Literal["preparing", "ready", "served", "cancelled"]


@tables.post("/tabs/{tab_id}/lines/{line_id}")
def kitchen_step(access: allowed("pos.sell"), db: DB, tab_id: str, line_id: str, body: KitchenIn) -> dict:
    t = found(db, PosTab, tab_id, "table order")
    pos.kitchen_step(t, line_id, body.to)
    db.commit()
    return tab_out(db, t)


class TabPayIn(Api):
    payment_method: Literal["cash", "card", "ewallet"] = "cash"
    tendered_centavos: int = Field(0, ge=0, le=100_000_000_00)
    payment_ref: str | None = Field(None, max_length=60)


@tables.post("/tabs/{tab_id}/pay")
def pay_tab(access: allowed("pos.sell"), db: DB, tab_id: str, body: TabPayIn) -> dict:
    t = found(db, PosTab, tab_id, "table order")
    sale = pos.pay_tab(db, access.user, t, method=body.payment_method, tendered=body.tendered_centavos, payment_ref=body.payment_ref, discounts={})
    audit(db, access.user, "pos.sold", target=f"{sale.number} · {t.table_name}", target_type="pos_sale", target_id=sale.id)
    db.commit()
    return sale_out(sale)
