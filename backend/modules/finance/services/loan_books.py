"""Loans into the books (2026-12-04): a release (loan.released) is money out against loans receivable; a payment
(loan.paid) is money in against loans receivable (principal) and interest income. Booked once each. Accounts:
Accounting → Default accounts (receivables for the loans, sales for the interest until an interest income account
is set there)."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.finance.data.models import Account, JournalEntry
from modules.finance.services.ledger import Leg, post, settings as posting_settings

ACTOR = "Loans"
MONEY = {"cash": "cash_account_id", "bank": "bank_account_id", "card": "bank_account_id", "ewallet": "ewallet_account_id"}


def _acc(db, s, key):
    return db.get(Account, getattr(s, key)) if getattr(s, key) else None


def _once(db, number: str):
    return db.scalar(select(JournalEntry).where(JournalEntry.source == "loan", JournalEntry.reference == number))


def released(db: Session, data: dict) -> JournalEntry | None:
    number, amount = str(data.get("number") or "")[:60], int(data.get("principalCentavos") or 0)
    if not number or amount <= 0:
        return None
    if (done := _once(db, number)) is not None:
        return done
    s = posting_settings(db)
    legs = [Leg(_acc(db, s, "receivables_account_id"), debit=amount, description="Loans receivable"),
            Leg(_acc(db, s, MONEY.get(str(data.get("method")), "cash_account_id")), credit=amount)]
    on = date.fromisoformat(str(data["on"])) if data.get("on") else date.today()
    return post(db, on, f"Loan {number} released to {data.get('borrower') or 'borrower'}"[:300], legs, ACTOR, reference=number, source="loan")


def paid(db: Session, data: dict) -> JournalEntry | None:
    number = str(data.get("number") or "")[:60]
    principal, interest = int(data.get("principalCentavos") or 0), int(data.get("interestCentavos") or 0)
    if not number or principal + interest <= 0:
        return None
    if (done := _once(db, number)) is not None:
        return done
    s = posting_settings(db)
    legs = [Leg(_acc(db, s, MONEY.get(str(data.get("method")), "cash_account_id")), debit=principal + interest),
            Leg(_acc(db, s, "receivables_account_id"), credit=principal, description="Loans receivable"),
            Leg(_acc(db, s, "sales_account_id"), credit=interest, description="Interest income")]
    on = date.fromisoformat(str(data["on"])) if data.get("on") else date.today()
    return post(db, on, f"Payment on loan {data.get('loan') or number} ({data.get('borrower') or 'borrower'})"[:300], legs, ACTOR, reference=number, source="loan")
