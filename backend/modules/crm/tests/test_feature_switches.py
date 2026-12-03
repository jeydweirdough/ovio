"""A company's feature switches (2026-12-04, the Platform's Kind of business): a switched-off feature is refused,
and with Rx checks off quotes are never marked Rx. Not connected to the Platform, everything is on."""

from modules.crm.auth import company as company_mod
from modules.crm.auth.company import Standing, feature_on
from modules.crm.config import Settings


def test_not_connected_means_every_feature_is_on():
    assert feature_on(Settings(_env_file=None), "getmeds", "rx_checks") is True


def test_the_company_pass_decides_once_connected(monkeypatch):
    settings = Settings(_env_file=None, platform_api_url="http://platform.test")
    monkeypatch.setattr(company_mod, "standing", lambda s, slug: Standing(True, "Getmeds", features={"rx_checks": False, "field_sales": True}))
    assert feature_on(settings, "getmeds", "rx_checks") is False
    assert feature_on(settings, "getmeds", "field_sales") is True
    assert feature_on(settings, "getmeds", "a_new_feature_it_hasnt_heard_of") is True  # not said: on


def test_a_switched_off_feature_is_refused(client, ana, monkeypatch):
    assert client.get("/assistance", headers=ana).status_code == 200
    monkeypatch.setattr(company_mod, "feature_on", lambda settings, slug, key: key != "patient_assistance")
    r = client.get("/assistance", headers=ana)
    assert r.status_code == 403 and "switched this feature off" in r.json()["detail"]
    assert client.get("/field/plan", headers=ana).status_code != 403  # field sales is still on
