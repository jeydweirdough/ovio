"""Making things (services/making.py): bills of materials and recipes, and production orders. Bills of materials and
production orders are the Manufacturing feature ("production"); recipes are a kitchen's ("tables")."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import Field
from sqlalchemy import select

from modules.inventory.auth.access import allowed
from modules.inventory.api.shared import Api, found, iso
from modules.inventory.data.audit import audit
from modules.inventory.auth.deps import DB, needs_feature
from modules.inventory.data.models import Bom, Product, ProductionOrder, Warehouse
from modules.inventory.services import making
from modules.inventory.services.stock import conflict, next_number

router = APIRouter(prefix="/inventory", tags=["making"])


def bom_out(b: Bom) -> dict:
    return {"id": b.id, "kind": b.kind, "makes": b.makes, "isActive": b.is_active, "note": b.note,
            "product": {"id": b.product.id, "name": b.product.name, "sku": b.product.sku, "unit": b.product.unit_code},
            "lines": [{"componentId": ln.component_id, "name": ln.component.name, "sku": ln.component.sku, "unit": ln.component.unit_code,
                       "quantity": ln.quantity, "unitCost": ln.component.cost_price} for ln in b.lines],
            "costPerBatch": sum(ln.quantity * (ln.component.cost_price or 0) for ln in b.lines)}


def order_out(o: ProductionOrder) -> dict:
    return {"id": o.id, "number": o.number, "status": o.status, "quantity": o.quantity, "plannedOn": o.planned_on.isoformat() if o.planned_on else None,
            "product": {"id": o.product.id, "name": o.product.name, "sku": o.product.sku}, "warehouse": {"id": o.warehouse.id, "name": o.warehouse.name},
            "bomId": o.bom_id, "needs": [{"componentId": cid, "quantity": q} for cid, q in making.needs(o.bom, o.quantity).items()],
            "costCentavos": o.cost_centavos, "createdBy": o.created_by, "createdAt": iso(o.created_at), "doneBy": o.done_by, "doneAt": iso(o.done_at), "note": o.note}


@router.get("/boms")
def boms(_: allowed("production.view"), db: DB, kind: Literal["production", "recipe"] | None = None) -> dict:
    query = select(Bom).where(Bom.is_active)
    if kind:
        query = query.where(Bom.kind == kind)
    return {"items": [bom_out(b) for b in db.scalars(query.order_by(Bom.created_at.desc()))]}


class BomLineIn(Api):
    component_id: str = Field(max_length=36)
    quantity: int = Field(ge=1, le=10**7)


class BomIn(Api):
    product_id: str = Field(max_length=36)
    kind: Literal["production", "recipe"] = "production"
    makes: int = Field(1, ge=1, le=10**6)
    note: str | None = Field(None, max_length=300)
    lines: list[BomLineIn] = Field(min_length=1, max_length=200)


@router.post("/boms", status_code=201)
def add_bom(access: allowed("production.edit"), db: DB, body: BomIn) -> dict:
    product = found(db, Product, body.product_id, "item")
    b = making.save(db, Bom(), product, body.kind, body.makes, [x.model_dump(by_alias=True) for x in body.lines], body.note)
    db.add(b)
    db.flush()
    audit(db, access.user, "bom.saved", target=product.name, target_type="bom", target_id=b.id)
    db.commit()
    return bom_out(b)


@router.put("/boms/{bom_id}")
def change_bom(access: allowed("production.edit"), db: DB, bom_id: str, body: BomIn) -> dict:
    b = found(db, Bom, bom_id, "bill of materials")
    making.save(db, b, found(db, Product, body.product_id, "item"), body.kind, body.makes, [x.model_dump(by_alias=True) for x in body.lines], body.note)
    audit(db, access.user, "bom.saved", target=b.product.name, target_type="bom", target_id=b.id)
    db.commit()
    return bom_out(b)


@router.post("/boms/{bom_id}/off")
def switch_off_bom(access: allowed("production.edit"), db: DB, bom_id: str) -> dict:
    b = found(db, Bom, bom_id, "bill of materials")
    b.is_active = False
    audit(db, access.user, "bom.switched_off", target=b.product.name, target_type="bom", target_id=b.id)
    db.commit()
    return bom_out(b)


@router.get("/production-orders", dependencies=[needs_feature("production")])
def production_orders(_: allowed("production.view"), db: DB, status: str = Query("draft", max_length=10)) -> dict:
    query = select(ProductionOrder)
    if status != "all":
        query = query.where(ProductionOrder.status == status)
    return {"items": [order_out(o) for o in db.scalars(query.order_by(ProductionOrder.created_at.desc()).limit(300))]}


class OrderIn(Api):
    bom_id: str = Field(max_length=36)
    warehouse_id: str = Field(max_length=36)
    quantity: int = Field(ge=1, le=10**7)
    planned_on: date | None = None
    note: str | None = Field(None, max_length=300)


@router.post("/production-orders", status_code=201, dependencies=[needs_feature("production")])
def plan(access: allowed("production.edit"), db: DB, body: OrderIn) -> dict:
    b = found(db, Bom, body.bom_id, "bill of materials")
    if not b.is_active or b.kind != "production":
        raise conflict("Pick an active bill of materials.")
    w = found(db, Warehouse, body.warehouse_id, "warehouse")
    o = ProductionOrder(number=next_number(db, "MO"), bom_id=b.id, bom=b, product_id=b.product_id, product=b.product, warehouse_id=w.id, warehouse=w,
                        quantity=body.quantity, planned_on=body.planned_on, note=body.note, created_by=access.user.full_name)
    db.add(o)
    db.flush()
    audit(db, access.user, "production.planned", target=f"{o.number} · {b.product.name} × {o.quantity}", target_type="production_order", target_id=o.id)
    db.commit()
    return order_out(o)


@router.get("/production-orders/{order_id}", dependencies=[needs_feature("production")])
def read_order(_: allowed("production.view"), db: DB, order_id: str) -> dict:
    return order_out(found(db, ProductionOrder, order_id, "production order"))


@router.post("/production-orders/{order_id}/done", dependencies=[needs_feature("production")])
def done(access: allowed("production.make"), db: DB, order_id: str) -> dict:
    o = found(db, ProductionOrder, order_id, "production order")
    making.finish(db, access.user, o)
    audit(db, access.user, "production.done", target=o.number, target_type="production_order", target_id=o.id)
    db.commit()
    return order_out(o)


@router.post("/production-orders/{order_id}/cancel", dependencies=[needs_feature("production")])
def cancel(access: allowed("production.edit"), db: DB, order_id: str) -> dict:
    o = found(db, ProductionOrder, order_id, "production order")
    if o.status != "draft":
        raise conflict(f"This production order is {o.status}.")
    o.status = "cancelled"
    audit(db, access.user, "production.cancelled", target=o.number, target_type="production_order", target_id=o.id)
    db.commit()
    return order_out(o)
