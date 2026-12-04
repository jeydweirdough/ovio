"""Counter sales into the books (2026-12-04): a closed shift from Inventory's point of sale is one journal entry,
booked once: money in against sales and output VAT."""
from datetime import date

from .test_ledger import balances
from .test_tax_api import ana, app, client  # noqa: F401 (fixtures)


def test_a_closed_shift_is_booked_once(app, client, ana):  # noqa: F811
    from modules.finance.services.pos_sales import book
    data = {"number": "SH-2026-00001", "warehouse": "Main store", "closedOn": date.today().isoformat(), "cashCentavos": 41_200,
            "cardCentavos": 0, "ewalletCentavos": 0, "netCentavos": 40_000, "vatCentavos": 1_200, "costCentavos": 0, "shortCentavos": 200}
    with app.state.sessions() as db:
        first = book(db, data)
        db.commit()
        assert first.source == "pos" and "short by 2.00" in first.memo
        assert book(db, data).id == first.id  # heard twice: booked once
    got = balances(client, ana)
    assert got["4000"] == 40_000 and got["2200"] == 1_200 and sum(v for k, v in got.items() if k not in ("4000", "2200")) == 41_200


def test_a_service_payment_is_booked_once_with_its_vat(app, client, ana):  # noqa: F811
    from modules.finance.services.service_sales import book
    data = {"number": "JO-202612-0001/1", "document": "JO-202612-0001", "customer": "Pedro", "on": date.today().isoformat(),
            "method": "cash", "amountCentavos": 112_000}
    with app.state.sessions() as db:
        first = book(db, data)
        db.commit()
        assert book(db, data).id == first.id
    got = balances(client, ana)
    assert got["4000"] == 100_000 and got["2200"] == 12_000


def test_a_loan_release_and_payment_are_booked(app, client, ana):  # noqa: F811
    from modules.finance.services.loan_books import paid, released
    today = date.today().isoformat()
    with app.state.sessions() as db:
        released(db, {"number": "LN-1", "borrower": "Pedro", "on": today, "method": "cash", "principalCentavos": 1_000_000})
        paid(db, {"number": "LN-1/1", "loan": "LN-1", "borrower": "Pedro", "on": today, "method": "cash", "principalCentavos": 70_000, "interestCentavos": 30_000})
        paid(db, {"number": "LN-1/1", "loan": "LN-1", "borrower": "Pedro", "on": today, "method": "cash", "principalCentavos": 70_000, "interestCentavos": 30_000})
        db.commit()
    got = balances(client, ana)
    assert got["1100"] == 1_000_000 - 70_000 and got["4000"] == 30_000
