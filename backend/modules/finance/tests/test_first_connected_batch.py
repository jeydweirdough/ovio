"""Approved first batch: approved books and final period checks. Synthetic only."""
from datetime import date,timedelta
from sqlalchemy import func,select
import pytest
from modules.finance.services.bir import bir_reports as bir
from modules.finance.data.models import Bill,Invoice,JournalEntry,JournalLine,LedgerSettings,PaymentVoucher,VoucherLine,BankReconciliation
from modules.finance.api.banking import period_moves
from .test_concurrent_saves import app  # noqa: F401
from .test_tax_api import ana,ben,client  # noqa: F401
from .test_ledger import accounts


def entry(client,ben,on=None,amount=10000):
    a=accounts(client,ben)
    made=client.post('/finance/ledger/entries',json={'date':(on or date.today()).isoformat(),'memo':'Synthetic batch approval cost','lines':[
        {'accountId':a['6500']['id'],'debitCentavos':amount},
        {'accountId':a['1010']['id'],'creditCentavos':amount}]},headers=ben)
    assert made.status_code==201,made.text
    return made.json(),a


def report_amounts(app,client,ana,start,end):
    with app.state.sessions() as db:
        return {
            'journal':bir.general_journal(db,start,end)['totals']['debitCentavos'],
            'cash':bir.cash_disbursements(db,start,end)['totals']['amountCentavos'],
            'expense':bir.income_statement(db,start,end)['totals']['expensesCentavos'],
            'balanceMoves':sum(d for d,c in bir.balances(db,start=start,end=end).values()),
            'ledgerRows':sum(len(a['rows']) for a in bir.general_ledger(db,start,end)['accounts']),
            'equityMoves':sum(d for d,c in period_moves(db,start,end).values()),
            'bank':next(a['bookBalanceCentavos'] for a in client.get('/finance/bank/accounts',headers=ana).json()['accounts'] if a['code']=='1010'),
        }


def test_reports_exclude_waiting_and_rejected_but_include_approved(app,client,ana,ben):
    e,_=entry(client,ben);today=date.today()
    amounts=report_amounts(app,client,ana,today,today)
    assert set(amounts.values())=={0},amounts
    assert client.post(f"/finance/ledger/entries/{e['id']}/reject",json={'reason':'Synthetic rejection'},headers=ana).status_code==200
    assert set(report_amounts(app,client,ana,today,today).values())=={0}
    approved,_=entry(client,ben)
    assert client.post(f"/finance/ledger/entries/{approved['id']}/approve",headers=ana).status_code==200
    amounts=report_amounts(app,client,ana,today,today)
    assert amounts=={'journal':10000,'cash':10000,'expense':10000,'balanceMoves':10000,'ledgerRows':2,'equityMoves':10000,'bank':-10000},amounts


def test_bank_matching_cannot_select_unapproved_lines(app,client,ana,ben):
    e,a=entry(client,ben)
    r=client.post('/finance/bank/reconciliations',json={'accountId':a['1010']['id'],'statementDate':date.today().isoformat(),'statementBalanceCentavos':-10000},headers=ana)
    assert r.status_code==201,r.text
    path=f"/finance/bank/reconciliations/{r.json()['id']}"
    assert client.get(path,headers=ana).json()['lines']==[]
    assert client.post(path+'/finish',headers=ana).status_code==409
    assert client.post(f"/finance/ledger/entries/{e['id']}/approve",headers=ana).status_code==200
    lines=client.get(path,headers=ana).json()['lines'];assert len(lines)==1
    assert client.put(path+'/cleared',json={'lineIds':[lines[0]['id']]},headers=ana).status_code==200
    assert client.post(path+'/finish',headers=ana).json()['status']=='done'


def test_closed_period_refuses_late_approval_and_allows_rejection(app,client,ana,ben):
    on=date.today()-timedelta(days=40);e,_=entry(client,ben,on)
    assert client.put('/finance/period-lock',json={'lockedUntil':on.isoformat()},headers=ana).status_code==200
    result=client.post(f"/finance/ledger/entries/{e['id']}/approve",headers=ana)
    assert result.status_code==409 and 'closed' in result.text,result.text
    with app.state.sessions() as db:
        assert db.get(JournalEntry,e['id']).status=='waiting'
        assert db.get(JournalEntry,e['id']).decided_at is None
    assert client.post(f"/finance/ledger/entries/{e['id']}/reject",json={'reason':'Synthetic rejected closed item'},headers=ana).status_code==200


def test_bulk_approval_skips_closed_entries_and_keeps_open_ones(app,client,ana,ben):
    on=date.today()-timedelta(days=40)
    closed,_=entry(client,ben,on);opened,_=entry(client,ben)
    assert client.put('/finance/period-lock',json={'lockedUntil':on.isoformat()},headers=ana).status_code==200
    result=client.post('/finance/ledger/entries/approve',json={'ids':[closed['id'],opened['id']]},headers=ana)
    assert result.status_code==200,result.text
    assert result.json()['approved']==[opened['number']]
    assert len(result.json()['skipped'])==1 and 'closed' in result.json()['skipped'][0]['reason']
    with app.state.sessions() as db:
        assert db.get(JournalEntry,closed['id']).status=='waiting'
        assert db.get(JournalEntry,opened['id']).status=='approved'


def test_waiting_opening_and_rejected_reversal_never_change_approved_books(app,client,ana,ben):
    old,_=entry(client,ben,date.today()-timedelta(days=10))
    with app.state.sessions() as db:
        assert bir.general_ledger(db,date.today(),date.today())['accounts']==[]
    assert client.post(f"/finance/ledger/entries/{old['id']}/approve",headers=ana).status_code==200
    with app.state.sessions() as db:
        ledger=bir.general_ledger(db,date.today(),date.today())
        assert next(a for a in ledger['accounts'] if a['code']=='1010')['openingCentavos']==-10000
    reversed_=client.post(f"/finance/ledger/entries/{old['id']}/reverse",json={},headers=ben)
    assert reversed_.status_code==201,reversed_.text
    with app.state.sessions() as db:assert sum(c for d,c in bir.balances(db,end=date.today()).values())==10000
    assert client.post(f"/finance/ledger/entries/{reversed_.json()['id']}/reject",json={'reason':'Synthetic rejected reversal'},headers=ana).status_code==200
    with app.state.sessions() as db:assert sum(c for d,c in bir.balances(db,end=date.today()).values())==10000
    new=client.post(f"/finance/ledger/entries/{old['id']}/reverse",json={},headers=ben)
    assert new.status_code==201,new.text
    assert client.post(f"/finance/ledger/entries/{new.json()['id']}/approve",headers=ana).status_code==200
    with app.state.sessions() as db:
        assert all(d==c for d,c in bir.balances(db,end=date.today()).values())


def test_old_unapproved_cleared_ids_cannot_be_finished_silently(app,client,ana,ben):
    e,a=entry(client,ben)
    r=client.post('/finance/bank/reconciliations',json={'accountId':a['1010']['id'],'statementDate':date.today().isoformat(),'statementBalanceCentavos':0},headers=ana)
    with app.state.sessions() as db:
        line=db.scalar(select(JournalLine).where(JournalLine.entry_id==e['id'],JournalLine.account_id==a['1010']['id']))
        rec=db.get(BankReconciliation,r.json()['id']);rec.cleared=[line.id];db.commit()
    refused=client.post(f"/finance/bank/reconciliations/{r.json()['id']}/finish",headers=ana)
    assert refused.status_code==409 and 'approved books' in refused.text
    with app.state.sessions() as db:assert db.get(BankReconciliation,r.json()['id']).status=='open'


def test_reopening_is_explicit_and_keeps_the_original_entry_date(app,client,ana,ben):
    on=date.today()-timedelta(days=40);e,_=entry(client,ben,on)
    assert client.put('/finance/period-lock',json={'lockedUntil':on.isoformat()},headers=ana).status_code==200
    assert client.post(f"/finance/ledger/entries/{e['id']}/approve",headers=ana).status_code==409
    assert client.put('/finance/period-lock',json={'lockedUntil':None},headers=ana).status_code==200
    assert client.post(f"/finance/ledger/entries/{e['id']}/approve",headers=ana).status_code==200
    with app.state.sessions() as db:assert db.get(JournalEntry,e['id']).entry_date==on


@pytest.mark.parametrize('closing_first',[True,False])
def test_period_close_and_approval_have_a_consistent_order(app,client,ana,ben,monkeypatch,closing_first):
    from modules.finance.api import banking,ledger as journal
    from .test_concurrent_saves import race
    on=date.today()-timedelta(days=40);e,_=entry(client,ben,on)
    close=lambda:client.put('/finance/period-lock',json={'lockedUntil':on.isoformat()},headers=ana)
    approve=lambda:client.post(f"/finance/ledger/entries/{e['id']}/approve",headers=ana)
    if closing_first:
        first,second=race(monkeypatch,banking,'audit',close,approve)
        assert (first.status_code,second.status_code)==(200,409),(first.text,second.text)
    else:
        first,second=race(monkeypatch,journal,'require_open_period',approve,close)
        assert (first.status_code,second.status_code)==(200,200),(first.text,second.text)
    with app.state.sessions() as db:
        assert db.get(JournalEntry,e['id']).status==('waiting' if closing_first else 'approved')
        assert db.get(LedgerSettings,1).locked_until==on
