"""The counter (point of sale, 2026-12-04): a shift on a store, sales paid on the spot that take stock out at once,
a void that puts it back, and a close that counts the drawer and tells Finance the shift's totals."""
from sqlalchemy import select

from modules.inventory.tests.conftest import level, receive


def test_a_shift_sells_voids_and_closes(app, ana, world):
    vat_item = ana.post("/inventory/products", {"sku": "SOAP", "name": "Soap bar", "costPrice": 2000, "sellingPrice": 5600, "taxRateBp": 1200})["id"]
    receive(ana, world["mnl"], [{"productId": world["gloves"], "quantity": 10}, {"productId": vat_item, "quantity": 20}])
    reg = ana.get("/inventory/pos", warehouse=world["mnl"])
    assert reg["shift"] is None and reg["can"]["sell"]
    shift = ana.post("/inventory/pos/shifts", {"warehouseId": world["mnl"], "openingCashCentavos": 100_000})
    ana.post("/inventory/pos/shifts", {"warehouseId": world["mnl"], "openingCashCentavos": 0}, expect=409)  # one open shift per store

    found = ana.get("/inventory/pos/items", warehouse=world["mnl"], q="SOAP")["items"]
    assert found[0]["id"] == vat_item and found[0]["available"] == 20

    # 2 soap (VAT inside the price) and a box of gloves, paid in cash.
    sale = ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "clientId": "c-1", "paymentMethod": "cash", "tenderedCentavos": 50_000,
                                              "lines": [{"productId": vat_item, "quantity": 2}, {"productId": world["gloves"], "quantity": 1, "discountCentavos": 2000}]})
    assert sale["totalCentavos"] == 11_200 + 30_000 and sale["vatCentavos"] == 1_200 and sale["changeCentavos"] == 50_000 - 41_200
    assert sale["number"].startswith("OR-")
    again = ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "clientId": "c-1", "paymentMethod": "cash", "tenderedCentavos": 50_000,
                                              "lines": [{"productId": vat_item, "quantity": 2}]})
    assert again["id"] == sale["id"]  # the register sent it twice: kept once
    assert level(ana, vat_item, world["mnl"])["onHand"] == 18 and level(ana, world["gloves"], world["mnl"])["onHand"] == 9

    # Not enough stock, or not enough cash: refused, nothing taken.
    ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "lines": [{"productId": world["gloves"], "quantity": 50}], "tenderedCentavos": 10**8}, expect=409)
    ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "lines": [{"productId": vat_item, "quantity": 1}], "tenderedCentavos": 100}, expect=409)

    card = ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "paymentMethod": "card", "paymentRef": "APPR-1", "lines": [{"productId": vat_item, "quantity": 1}]})
    voided = ana.post(f"/inventory/pos/sales/{card['id']}/void", {"reason": "Wrong item"})
    assert voided["status"] == "voided" and level(ana, vat_item, world["mnl"])["onHand"] == 18

    closed = ana.post(f"/inventory/pos/shifts/{shift['id']}/close", {"countedCashCentavos": 141_000})
    t = closed["totals"]
    assert closed["status"] == "closed" and t["salesCount"] == 1 and t["voided"] == 1
    assert closed["expectedCashCentavos"] == 100_000 + 41_200 and t["costCentavos"] == 2 * 2000 + 18500
    ana.post("/inventory/pos/sales", {"shiftId": shift["id"], "lines": [{"productId": vat_item, "quantity": 1}], "tenderedCentavos": 10_000}, expect=409)

    # Finance hears the shift's totals.
    from modules.inventory.links.business_events import OutboxEvent
    from modules.inventory.tests.test_platform_roles import database
    with database(app)() as db:
        event = db.scalar(select(OutboxEvent).where(OutboxEvent.kind == "pos.shift_closed"))
        assert event.data["cashCentavos"] == 41_200 and event.data["vatCentavos"] == 1_200 and event.data["shortCentavos"] == 200


def test_the_counter_is_refused_when_switched_off(ana, monkeypatch):
    from modules.inventory.auth import company as company_mod
    monkeypatch.setattr(company_mod, "feature_on", lambda settings, slug, key: key != "pos")
    r = ana.c.get("/inventory/pos", headers=ana.h)
    assert r.status_code == 403
