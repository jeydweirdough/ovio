"""Sample accounts for the sign-in page (2026-12-04): made on this computer, listed with their shared
password only off production, and able to sign straight in."""

from sqlalchemy import select

from modules.platform.config import Settings
from modules.platform.data.models import AccessRole
from modules.platform.services import demo_accounts
from modules.platform.tests.conftest import bearer, make_company, sign_in


def test_none_listed_until_made_then_each_signs_straight_in(app, client):
    assert client.get("/public/demo-accounts").json() == {"accounts": []}
    company = make_company(client, bearer(sign_in(client)), name="Getmeds", apps=("crm", "inventory"))
    with app.state.sessions() as db:
        db.add(AccessRole(company_id=company["id"], name="Administrator", is_admin=True))
        db.add(AccessRole(company_id=company["id"], name="Warehouse"))
        db.commit()
        said = demo_accounts.seed(db, company["slug"])
        db.commit()
    assert any("warehouse@demo.ovio.test" in s for s in said)
    assert any("skipped" in s and "Pharmacist" in s for s in said)  # a role the company doesn't have

    listed = client.get("/public/demo-accounts").json()["accounts"]
    emails = {a["email"] for a in listed}
    assert {"admin@demo.ovio.test", "warehouse@demo.ovio.test", "operator@demo.ovio.test"} <= emails
    assert "pharmacist@demo.ovio.test" not in emails
    assert all(a["password"] == demo_accounts.PASSWORD for a in listed)

    r = client.post("/identity/login", json={"email": "warehouse@demo.ovio.test", "password": demo_accounts.PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["mustChangePassword"] is False and r.json()["offerTwoStep"] is False

    # Seeding again puts them right and adds nothing twice.
    with app.state.sessions() as db:
        assert not any(s.startswith("+") for s in demo_accounts.seed(db, company["slug"]))


def test_never_in_production():
    assert Settings(_env_file=None, environment="production").demo_accounts_on is False
    assert Settings(_env_file=None, environment="production", demo_accounts=True).demo_accounts_on is False
    assert Settings(_env_file=None, environment="development").demo_accounts_on is True
    assert Settings(_env_file=None, environment="development", demo_accounts=False).demo_accounts_on is False


def test_the_list_is_not_there_in_production(app, client):
    from modules.platform.auth.deps import get_settings_dep

    app.dependency_overrides[get_settings_dep] = lambda: Settings(_env_file=None, environment="production")
    try:
        assert client.get("/public/demo-accounts").status_code == 404
    finally:
        app.dependency_overrides.clear()
