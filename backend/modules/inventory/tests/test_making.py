"""Making things (2026-12-04): a production order uses its components and brings the item in at their cost; a
kitchen's recipe takes its ingredients out as the dish sells; table orders go to the kitchen and are paid at the end."""
from modules.inventory.tests.conftest import level, receive


def test_a_production_order_makes_the_item_from_its_components(ana, world):
    flour = ana.post("/inventory/products", {"sku": "FLOUR", "name": "Flour 1kg", "costPrice": 5000})["id"]
    sugar = ana.post("/inventory/products", {"sku": "SUGAR", "name": "Sugar 1kg", "costPrice": 7000})["id"]
    bread = ana.post("/inventory/products", {"sku": "BREAD", "name": "Bread loaf", "sellingPrice": 9000})["id"]
    receive(ana, world["mnl"], [{"productId": flour, "quantity": 10}, {"productId": sugar, "quantity": 5}])
    bom = ana.post("/inventory/boms", {"productId": bread, "makes": 10, "lines": [{"componentId": flour, "quantity": 2}, {"componentId": sugar, "quantity": 1}]})
    assert bom["costPerBatch"] == 17_000
    ana.post("/inventory/boms", {"productId": bread, "lines": [{"componentId": bread, "quantity": 1}]}, expect=409)  # not its own component
    too_many = ana.post("/inventory/production-orders", {"bomId": bom["id"], "warehouseId": world["mnl"], "quantity": 100})
    ana.post(f"/inventory/production-orders/{too_many['id']}/done", expect=409)  # 20 flour needed, 10 on hand
    mo = ana.post("/inventory/production-orders", {"bomId": bom["id"], "warehouseId": world["mnl"], "quantity": 30})
    done = ana.post(f"/inventory/production-orders/{mo['id']}/done")
    assert done["status"] == "done" and done["costCentavos"] == 6 * 5000 + 3 * 7000
    assert level(ana, bread, world["mnl"])["onHand"] == 30 and level(ana, flour, world["mnl"])["onHand"] == 4 and level(ana, sugar, world["mnl"])["onHand"] == 2
    assert ana.get(f"/inventory/products/{bread}")["costPrice"] == round(51_000 / 30)


def test_a_dish_uses_its_recipe_and_table_orders_reach_the_kitchen(ana, world):
    rice = ana.post("/inventory/products", {"sku": "RICE", "name": "Rice (cup)", "costPrice": 1000})["id"]
    chicken = ana.post("/inventory/products", {"sku": "CHKN", "name": "Chicken (piece)", "costPrice": 4000})["id"]
    meal = ana.post("/inventory/products", {"sku": "MEAL1", "name": "Chicken meal", "productType": "consumable", "sellingPrice": 15000})["id"]
    receive(ana, world["mnl"], [{"productId": rice, "quantity": 20}, {"productId": chicken, "quantity": 10}])
    ana.post("/inventory/boms", {"productId": meal, "kind": "recipe", "lines": [{"componentId": rice, "quantity": 1}, {"componentId": chicken, "quantity": 1}]})
    shift = ana.post("/inventory/pos/shifts", {"warehouseId": world["mnl"], "openingCashCentavos": 0})
    tab = ana.post("/inventory/pos/tabs", {"shiftId": shift["id"], "tableName": "Table 4", "guests": 2})
    ana.post("/inventory/pos/tabs", {"shiftId": shift["id"], "tableName": "table 4"}, expect=409)
    tab = ana.post(f"/inventory/pos/tabs/{tab['id']}/order", {"items": [{"productId": meal, "quantity": 2, "note": "No gravy"}]})
    line = tab["lines"][0]
    kitchen = ana.get("/inventory/pos/kitchen", warehouse=world["mnl"])["items"]
    assert kitchen[0]["tableName"] == "Table 4" and kitchen[0]["note"] == "No gravy"
    ana.post(f"/inventory/pos/tabs/{tab['id']}/lines/{line['id']}", {"to": "preparing"})
    ana.post(f"/inventory/pos/tabs/{tab['id']}/lines/{line['id']}", {"to": "cancelled"}, expect=409)  # the kitchen started it
    ana.post(f"/inventory/pos/tabs/{tab['id']}/lines/{line['id']}", {"to": "served"})
    sale = ana.post(f"/inventory/pos/tabs/{tab['id']}/pay", {"paymentMethod": "cash", "tenderedCentavos": 30_000})
    assert sale["totalCentavos"] == 30_000 and sale["customerName"] == "Table 4"
    assert level(ana, rice, world["mnl"])["onHand"] == 18 and level(ana, chicken, world["mnl"])["onHand"] == 8
    closed = ana.post(f"/inventory/pos/shifts/{shift['id']}/close", {"countedCashCentavos": 30_000})
    assert closed["totals"]["costCentavos"] == 2 * (1000 + 4000)
