"""No company review (2026-12-04, owner: "Clean 2MG"): Finance uses its accounts and suppliers as they are,
and takes its own company's events whichever company it is. Fictional records only."""
from datetime import date
import pytest
from fastapi import HTTPException
from sqlalchemy import inspect, select
from modules.finance.data.models import Account, JournalEntry
from modules.finance.services.ledger import post, Leg
from .test_tax_api import app, client, ana  # noqa: F401 (fixtures)
from .test_payables import supplier


def test_new_accounts_and_suppliers_are_usable_at_once(app, client, ana):
    assert client.get('/finance/bills/choices', headers=ana).json()['accounts']
    s = supplier(client, ana)
    assert s['id'] in {x['id'] for x in client.get('/finance/suppliers', headers=ana).json()['items']}
    assert s['id'] in {x['id'] for x in client.get('/finance/bills/choices', headers=ana).json()['suppliers']}
    made = client.post('/finance/ledger/accounts', headers=ana, json={'code': 'TEST-1', 'name': 'TEST account', 'type': 'expense'})
    assert made.status_code == 201
    assert made.json()['id'] in {a['id'] for a in client.get('/finance/ledger/accounts', headers=ana).json()['items']}
    assert client.post('/finance/ledger/accounts/company-scope/approve', headers=ana, json={'accountIds': [made.json()['id']]}).status_code in (404, 405)
    with app.state.sessions() as db:
        assert 'nbfi_company_scope_reviews' not in inspect(db.get_bind()).get_table_names()


def test_an_exact_reversal_posts_and_a_false_one_is_refused(app):
    with app.state.sessions() as db:
        debit = db.scalar(select(Account).where(Account.code == '6500'))
        credit = db.scalar(select(Account).where(Account.code == '1000'))
        original = post(db, date(2026, 10, 1), 'TEST original', [Leg(debit, debit=100), Leg(credit, credit=100)], 'TEST')
        db.commit()
        with pytest.raises(HTTPException):
            post(db, date(2026, 10, 2), 'TEST fake', [Leg(debit, credit=200), Leg(credit, debit=200)], 'TEST', reverses=original)
        db.rollback()
        original = db.get(JournalEntry, original.id)
        reverse = post(db, date(2026, 10, 2), 'TEST reverse', [Leg(debit, credit=100), Leg(credit, debit=100)], 'TEST', reverses=original)
        db.commit()
        assert reverse.reverses_id == original.id


def test_finance_takes_its_own_companys_events(app, client, monkeypatch):
    from modules.finance.links import business_events
    from modules.finance.links.business_events import InboxEvent
    from .test_platform_roles import note
    from .test_platform_sign_in import PUBLIC
    app.state.settings.platform_public_key = PUBLIC
    called = []
    monkeypatch.setitem(business_events.HANDLERS, 'delivery.done', lambda *args: called.append(args[2]))
    event = {'id': 'TEST-other-company-event', 'kind': 'delivery.done', 'source': 'inventory', 'data': {}}
    r = client.post('/platform/events', json={'pass': note('event', event=event, slug='')})
    assert r.status_code == 404 and called == []
    r = client.post('/platform/events', json={'pass': note('event', event=event, slug='getmeds')})
    assert r.status_code == 204 and called == ['getmeds']
    with app.state.sessions() as db:
        assert db.get(InboxEvent, event['id']) is not None
