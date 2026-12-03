"""A company's feature switches (2026-12-04): Inventory refuses what is switched off, and leaves CPR alerts out
for a company without product registrations."""

from modules.inventory.auth import company as company_mod


def test_switched_off_features_are_refused(ana, monkeypatch):
    assert ana.c.get("/inventory/replenishment", headers=ana.h).status_code == 200
    monkeypatch.setattr(company_mod, "feature_on", lambda settings, slug, key: key not in ("replenishment", "quality_checks"))
    assert ana.c.get("/inventory/replenishment", headers=ana.h).status_code == 403
    assert ana.c.get("/inventory/quality-checks", headers=ana.h).status_code == 403
    assert ana.c.get("/inventory/consignment", headers=ana.h).status_code == 200  # its own switch, still on


def test_no_cpr_alerts_without_product_registrations(ana, world, monkeypatch):
    def keys():
        return {a["key"] for a in ana.get("/inventory/dashboard")["alerts"]}

    monkeypatch.setattr(company_mod, "feature_on", lambda settings, slug, key: key != "product_registrations")
    assert not {"cpr_expired", "cpr_expiring", "cpr_missing"} & keys()
