"""Making things (2026-12-04, owner: finish Manufacturing and Food and beverage).

A bill of materials says what goes into an item and how many one batch makes. A production order makes a quantity
of the item: when it's done its components leave stock and the item arrives, at the components' cost. A recipe is
the same record for a kitchen: a dish with a recipe isn't stocked; selling it takes its ingredients out instead
(services/pos.py).
"""
import math
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.inventory.data.models import Bom, BomLine, Product, ProductionOrder, User
from modules.inventory.services.stock import Ref, available, conflict, default_location, pick_out, post


def recipe_of(db: Session, product_id: str) -> Bom | None:
    return db.scalar(select(Bom).where(Bom.product_id == product_id, Bom.kind == "recipe", Bom.is_active))


def needs(bom: Bom, quantity: int) -> dict[str, int]:
    """Each component and how many of it `quantity` of the item takes (whole units, rounded up)."""
    out: dict[str, int] = {}
    for ln in bom.lines:
        out[ln.component_id] = out.get(ln.component_id, 0) + math.ceil(ln.quantity * quantity / bom.makes)
    return out


def save(db: Session, bom: Bom, product: Product, kind: str, makes: int, lines: list[dict], note: str | None) -> Bom:
    if not lines:
        raise conflict("Add at least one component.")
    ids = {ln["componentId"] for ln in lines}
    if product.id in ids:
        raise conflict("An item can't be one of its own components.")
    found = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(ids)))}
    if len(found) != len(ids):
        raise conflict("A component can't be found.")
    if any(p.product_type == "service" for p in found.values()):
        raise conflict("A service has no stock, so it can't be a component.")
    other = db.scalar(select(Bom).where(Bom.product_id == product.id, Bom.kind == kind, Bom.is_active, Bom.id != (bom.id or "")))
    if other is not None:
        raise conflict(f"{product.name} already has an active {'recipe' if kind == 'recipe' else 'bill of materials'}. Change that one, or switch it off first.")
    bom.product_id, bom.kind, bom.makes, bom.note = product.id, kind, makes, note
    bom.lines = [BomLine(position=i, component_id=ln["componentId"], quantity=ln["quantity"]) for i, ln in enumerate(lines)]
    return bom


def check_components(db: Session, wanted: dict[str, int], warehouse_id: str, where: str) -> None:
    for pid, qty in wanted.items():
        have = available(db, pid, warehouse_id)
        if have < qty:
            p = db.get(Product, pid)
            raise conflict(f"Only {max(have, 0)} of {p.name} are available in {where}; {qty} are needed.")


def take_components(db: Session, actor: User, wanted: dict[str, int], warehouse_id: str, ref: Ref, note: str) -> int:
    """Takes the components out (FEFO) and says what they cost."""
    cost = 0
    for pid, qty in wanted.items():
        p = db.get(Product, pid)
        pick_out(db, actor, kind="issue", product=p, warehouse_id=warehouse_id, quantity=qty, ref=ref, note=note)
        cost += (p.cost_price or 0) * qty
    return cost


def finish(db: Session, actor: User, order: ProductionOrder) -> None:
    if order.status != "draft":
        raise conflict(f"This production order is {order.status}.")
    wanted = needs(order.bom, order.quantity)
    check_components(db, wanted, order.warehouse_id, order.warehouse.name)
    ref = Ref("production", order.id, order.number)
    order.cost_centavos = take_components(db, actor, wanted, order.warehouse_id, ref, f"Used to make {order.product.name}")
    order.product.cost_price = round(order.cost_centavos / order.quantity)
    post(db, actor, kind="receive", product=order.product, quantity=order.quantity, ref=ref, location=default_location(db, order.warehouse_id),
         note="Made in production")
    order.status, order.done_by, order.done_at = "done", actor.full_name, datetime.now(UTC)
