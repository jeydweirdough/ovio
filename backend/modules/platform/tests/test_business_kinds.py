"""Kinds of business and feature switches (2026-12-04): a company starts General with the corporate roles,
its administrators pick a kind and switch single features, and every signed-in screen and app pass knows."""

from modules.platform.services import business_kinds as bk
from modules.platform.tests.test_company_access import getmeds, modules  # noqa: F401 (fixtures)


def test_a_new_company_is_general_with_the_corporate_roles(client, getmeds):
    h = getmeds["owner"]["h"]
    got = client.get("/identity/company/business", headers=h).json()
    assert got["kind"] == "general" and {k for k, v in got["features"].items() if v} == {"stock", "pipeline", "deliveries"}
    assert {k["key"] for k in got["kinds"]} >= {"general", "distribution", "pharma_distribution", "retail", "food", "lending"}
    roles = {r["name"] for r in client.get("/identity/access", headers=h).json()["roles"]}
    assert {"Owner / President", "General Manager", "Department Head", "Supervisor", "Staff", "Accountant", "Auditor"} <= roles
    assert client.get("/identity/me", headers=h).json()["features"] == got["features"]
    # Only administrators.
    assert client.get("/identity/company/business", headers=getmeds["jade"]["h"]).status_code == 403


def test_a_kind_switches_its_features_on_and_single_switches_stay_the_companys(client, getmeds):
    h = getmeds["owner"]["h"]
    r = client.put("/identity/company/business", json={"kind": "pharma_distribution"}, headers=h)
    assert r.status_code == 200, r.text
    on = {k for k, v in r.json()["features"].items() if v}
    assert on == set(bk.KIND["pharma_distribution"].features)

    r = client.put("/identity/company/business", json={"features": {"field_sales": False, "rx_checks": True}}, headers=h)
    assert r.json()["features"]["field_sales"] is False and r.json()["changed"] == ["field_sales"]  # rx_checks is the kind's already
    # Back to what the kind gives: nothing left to remember.
    r = client.put("/identity/company/business", json={"features": {"field_sales": True}}, headers=h)
    assert r.json()["changed"] == []

    # Another kind starts again from that kind.
    r = client.put("/identity/company/business", json={"kind": "retail"}, headers=h).json()
    assert {k for k, v in r["features"].items() if v} == set(bk.KIND["retail"].features)
    assert client.put("/identity/company/business", json={"kind": "spaceship"}, headers=h).status_code == 422
    assert client.put("/identity/company/business", json={"features": {"teleport": True}}, headers=h).status_code == 422


def test_every_kind_switches_only_known_features():
    for kind in bk.KINDS:
        assert set(kind.features) <= set(bk.FEATURE), kind.key
    assert bk.kind_of(None).key == "general" and bk.kind_of("nonsense").key == "general"
