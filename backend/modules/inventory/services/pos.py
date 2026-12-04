"""The counter (point of sale) for shops (2026-12-04, owner: finish the Retail store kind).

A cashier opens a shift on a warehouse (the store) with the cash in the drawer, rings up sales paid on the spot
(cash, card or e-wallet), and closes the shift by counting the drawer. Each sale takes its items out of stock at
once (FEFO, as a delivery does); voiding it on the same shift puts them back. When the shift closes, Finance hears
its totals (pos.shift_closed) and books them: money in, sales, output VAT, and the cost of what was sold.

Prices are the item's selling price; VAT is the item's rate, inside the price when the item's prices include tax.
"""
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.inventory.links import business_events
from modules.inventory.data.models import PosSale, PosSaleLine, PosShift, Product, User, Warehouse
from modules.inventory.services.stock import Ref, available, conflict, next_number, pick_out, post

METHODS = {"cash": "Cash", "card": "Card", "ewallet": "E-wallet"}
SELLABLE = ("stock", "consumable", "service")


def open_shift(db: Session, warehouse_id: str) -> PosShift | None:
    return db.scalar(select(PosShift).where(PosShift.warehouse_id == warehouse_id, PosShift.status == "open"))


def start(db: Session, actor: User, warehouse: Warehouse, opening_cash: int) -> PosShift:
    if open_shift(db, warehouse.id) is not None:
        raise conflict(f"{warehouse.name} already has an open shift. Close it first, or sell on it.")
    shift = PosShift(number=next_number(db, "SH"), warehouse_id=warehouse.id, opened_by_id=actor.id, opened_by=actor.full_name,
                     opening_cash=opening_cash)
    db.add(shift)
    db.flush()
    return shift


def line_figures(product: Product, quantity: int, discount: int) -> tuple[int, int]:
    """(total the customer pays for the line, the VAT in it)."""
    net = product.selling_price * quantity - discount
    bp = product.tax_rate_bp or 0
    if product.tax_inclusive:
        return net, round(net * bp / (10_000 + bp)) if bp else 0
    vat = round(net * bp / 10_000)
    return net + vat, vat


def sell(db: Session, actor: User, shift: PosShift, lines: list[dict], *, method: str, tendered: int, payment_ref: str | None,
         customer_name: str | None, customer_tin: str | None, client_id: str | None) -> PosSale:
    if shift.status != "open":
        raise conflict("This shift is closed. Open a new one to sell.")
    if client_id:
        kept = db.scalar(select(PosSale).where(PosSale.shift_id == shift.id, PosSale.client_id == client_id))
        if kept is not None:
            return kept
    if not lines:
        raise conflict("Add an item first.")
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_({ln["productId"] for ln in lines})))}
    from modules.inventory.services.making import needs, recipe_of
    wanted: dict[str, int] = {}  # what leaves stock: the items, or a dish's ingredients (its recipe)
    recipes = {}
    for ln in lines:
        p = products.get(ln["productId"])
        if p is None or p.status != "active" or p.product_type not in SELLABLE:
            raise conflict("An item in the sale can't be sold here (switched off, or not found).")
        if p.selling_price <= 0:
            raise conflict(f"{p.name} has no selling price. Set one on the item first.")
        recipe = recipes.get(p.id) or recipe_of(db, p.id)
        if recipe is not None:
            recipes[p.id] = recipe
            for cid, qty in needs(recipe, ln["quantity"]).items():
                wanted[cid] = wanted.get(cid, 0) + qty
        elif p.product_type != "service":
            wanted[p.id] = wanted.get(p.id, 0) + ln["quantity"]
    stocked = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(set(wanted))))}
    for pid, qty in wanted.items():
        if available(db, pid, shift.warehouse_id) < qty:
            raise conflict(f"Only {max(available(db, pid, shift.warehouse_id), 0)} of {stocked[pid].name} are available in {shift.warehouse.name}.")

    sale = PosSale(number=next_number(db, "OR"), client_id=client_id, shift_id=shift.id, warehouse_id=shift.warehouse_id,
                   cashier_id=actor.id, cashier=actor.full_name, customer_name=(customer_name or "").strip()[:160] or None,
                   customer_tin=(customer_tin or "").strip()[:20] or None, payment_method=method, payment_ref=(payment_ref or "").strip()[:60] or None)
    gross = discount = vat = total = cost = 0
    for i, ln in enumerate(lines):
        p = products[ln["productId"]]
        d = ln.get("discountCentavos") or 0
        if d < 0 or d > p.selling_price * ln["quantity"]:
            raise conflict(f"The discount on {p.name} is more than the line.")
        line_total, line_vat = line_figures(p, ln["quantity"], d)
        sale.lines.append(PosSaleLine(position=i, product_id=p.id, sku=p.sku, name=p.name, quantity=ln["quantity"], unit_price=p.selling_price,
                                      discount_centavos=d, tax_rate_bp=p.tax_rate_bp or 0, vat_centavos=line_vat, total_centavos=line_total,
                                      unit_cost=p.cost_price or 0))
        gross += p.selling_price * ln["quantity"]
        discount += d
        vat += line_vat
        total += line_total
        if p.id in recipes:
            unit_cost = sum((stocked[c].cost_price or 0) * q for c, q in needs(recipes[p.id], ln["quantity"]).items())
            cost += unit_cost
            sale.lines[-1].unit_cost = round(unit_cost / ln["quantity"])
        elif p.product_type != "service":
            cost += (p.cost_price or 0) * ln["quantity"]
    if method == "cash":
        if tendered < total:
            raise conflict("The cash given is less than the total.")
    else:
        tendered = total
    sale.gross_centavos, sale.discount_centavos, sale.vat_centavos, sale.total_centavos, sale.cost_centavos = gross, discount, vat, total, cost
    sale.tendered_centavos, sale.change_centavos = tendered, tendered - total
    db.add(sale)
    db.flush()
    ref = Ref("pos_sale", sale.id, sale.number)
    for pid, qty in wanted.items():
        pick_out(db, actor, kind="issue", product=stocked[pid], warehouse_id=shift.warehouse_id, quantity=qty, ref=ref, note="Sold at the counter")
    return sale


def void(db: Session, actor: User, sale: PosSale, reason: str) -> None:
    shift = db.get(PosShift, sale.shift_id)
    if sale.status == "voided":
        raise conflict("This sale is already voided.")
    if shift is None or shift.status != "open":
        raise conflict("Only a sale on an open shift can be voided. Return the items instead.")
    from modules.inventory.data.models import Movement
    ref = Ref("pos_sale", sale.id, sale.number)
    for m in db.scalars(select(Movement).where(Movement.reference_type == "pos_sale", Movement.reference_id == sale.id, Movement.quantity < 0)):
        post(db, actor, kind="return_in", product=m.product, quantity=-m.quantity, ref=ref, location=m.location, batch=m.batch,
             note=f"Voided: {reason}"[:300])
    sale.status, sale.void_reason, sale.voided_by, sale.voided_at = "voided", reason[:300], actor.full_name, datetime.now(UTC)


def totals(db: Session, shift: PosShift) -> dict:
    """The shift's completed sales, by payment method, and what the drawer should hold."""
    rows = db.execute(select(PosSale.payment_method, func.count(), func.coalesce(func.sum(PosSale.total_centavos), 0),
                             func.coalesce(func.sum(PosSale.vat_centavos), 0), func.coalesce(func.sum(PosSale.cost_centavos), 0))
                      .where(PosSale.shift_id == shift.id, PosSale.status == "completed").group_by(PosSale.payment_method)).all()
    by = {m: {"count": 0, "totalCentavos": 0} for m in METHODS}
    vat = cost = 0
    for method, count, total, v, c in rows:
        by[method] = {"count": int(count), "totalCentavos": int(total)}
        vat += int(v)
        cost += int(c)
    total = sum(x["totalCentavos"] for x in by.values())
    voided = db.scalar(select(func.count()).select_from(PosSale).where(PosSale.shift_id == shift.id, PosSale.status == "voided")) or 0
    return {"byMethod": by, "salesCount": sum(x["count"] for x in by.values()), "totalCentavos": total, "vatCentavos": vat,
            "netCentavos": total - vat, "costCentavos": cost, "voided": int(voided),
            "expectedCashCentavos": shift.opening_cash + by["cash"]["totalCentavos"]}


def close(db: Session, actor: User, shift: PosShift, counted: int, note: str | None, slug: str | None) -> dict:
    if shift.status != "open":
        raise conflict("This shift is already closed.")
    t = totals(db, shift)
    shift.status, shift.closed_by, shift.closed_at = "closed", actor.full_name, datetime.now(UTC)
    shift.expected_cash, shift.counted_cash, shift.note = t["expectedCashCentavos"], counted, (note or "").strip()[:300] or None
    if t["salesCount"]:
        business_events.emit(db, slug, "pos.shift_closed", {
            "number": shift.number, "warehouse": shift.warehouse.name, "closedOn": shift.closed_at.date().isoformat(),
            "cashCentavos": t["byMethod"]["cash"]["totalCentavos"], "cardCentavos": t["byMethod"]["card"]["totalCentavos"],
            "ewalletCentavos": t["byMethod"]["ewallet"]["totalCentavos"], "netCentavos": t["netCentavos"], "vatCentavos": t["vatCentavos"],
            "costCentavos": t["costCentavos"], "shortCentavos": t["expectedCashCentavos"] - counted})
    return t


# --- a restaurant's table orders (2026-12-04): dishes go to the kitchen as they're ordered, paid at the end -----------

KITCHEN = ("new", "preparing", "ready", "served")


def open_tab(db: Session, actor: User, shift: PosShift, table: str, guests: int):
    from modules.inventory.data.models import PosTab
    if shift.status != "open":
        raise conflict("This shift is closed. Open a new one first.")
    if db.scalar(select(PosTab).where(PosTab.shift_id == shift.id, PosTab.status == "open", func.lower(PosTab.table_name) == table.lower())):
        raise conflict(f"{table} already has an open order. Add to it.")
    tab = PosTab(shift_id=shift.id, table_name=table, guests=guests, lines=[], opened_by=actor.full_name)
    db.add(tab)
    db.flush()
    return tab


def add_to_tab(db: Session, tab, items: list[dict]) -> None:
    import uuid
    if tab.status != "open":
        raise conflict("This table's order is closed.")
    products = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_({i["productId"] for i in items})))}
    now = datetime.now(UTC).isoformat()
    added = []
    for i in items:
        p = products.get(i["productId"])
        if p is None or p.status != "active" or p.selling_price <= 0:
            raise conflict("An item can't be ordered (switched off, no price, or not found).")
        added.append({"id": str(uuid.uuid4()), "productId": p.id, "name": p.name, "quantity": i["quantity"], "note": (i.get("note") or "")[:120] or None,
                      "kitchen": "new", "sentAt": now})
    tab.lines = [*tab.lines, *added]


def kitchen_step(tab, line_id: str, to: str) -> None:
    lines = [dict(x) for x in tab.lines]
    line = next((x for x in lines if x["id"] == line_id), None)
    if line is None:
        raise conflict("That dish isn't on this order.")
    if to == "cancelled":
        if line["kitchen"] != "new":
            raise conflict("The kitchen has started it: it can't be taken off now.")
        lines.remove(line)
    else:
        if KITCHEN.index(to) <= KITCHEN.index(line["kitchen"]):
            raise conflict(f"It's already {line['kitchen']}.")
        line["kitchen"] = to
    tab.lines = lines


def pay_tab(db: Session, actor: User, tab, *, method: str, tendered: int, payment_ref: str | None, discounts: dict[str, int]) -> PosSale:
    if tab.status != "open":
        raise conflict("This table's order is already closed.")
    if not tab.lines:
        raise conflict("Nothing was ordered.")
    merged: dict[str, int] = {}
    for x in tab.lines:
        merged[x["productId"]] = merged.get(x["productId"], 0) + x["quantity"]
    shift = db.get(PosShift, tab.shift_id)
    sale = sell(db, actor, shift, [{"productId": pid, "quantity": q, "discountCentavos": discounts.get(pid, 0)} for pid, q in merged.items()],
                method=method, tendered=tendered, payment_ref=payment_ref, customer_name=tab.table_name, customer_tin=None, client_id=tab.id)
    tab.status, tab.sale_id = "paid", sale.id
    return sale
