"""What new work may use: an account or supplier that is chosen, and accounts that are switched on.

Finance keeps one company's books and uses its accounts and suppliers as they are. (Until 2026-12-04 a company
review, made for 2MG's reconciliation, held back accounts and suppliers nobody had verified; the owner removed it.)"""
from fastapi import HTTPException
from modules.finance.services.locks import begin_change


def require_ids(db, kind, ids, *, status_code=409):
    begin_change(db)
    if any(not id for id in ids):
        raise HTTPException(status_code, f'{"An account" if kind == "account" else "A supplier"} is missing. Choose one before recording new work.')


def require_bill(db, bill):
    require_ids(db, 'supplier', [bill.supplier_id])
    require_ids(db, 'account', [line.get('accountId') for line in bill.lines or []])
    from modules.finance.services.purchase_intake import guard_bill
    guard_bill(db, bill)


def require_posting(db, legs, reverses=None, *, source: str = 'manual'):
    if reverses is not None:
        expected = sorted((line.account_id, line.credit_centavos, line.debit_centavos) for line in reverses.lines if line.debit_centavos or line.credit_centavos)
        actual = sorted((leg.account.id, leg.debit, leg.credit) for leg in legs)
        if reverses.status != 'approved' or expected != actual:
            raise HTTPException(409, 'A historical reversal must exactly reverse the original entry.')
        return
    checked = [leg for leg in legs if leg.account.type not in ('income', 'expense')] if source == 'closing' else legs
    if any(not leg.account.is_active for leg in checked):
        raise HTTPException(409, 'A posting account is switched off. Review the account setup before recording new work.')
    if checked:
        require_ids(db, 'account', [leg.account.id for leg in checked])
