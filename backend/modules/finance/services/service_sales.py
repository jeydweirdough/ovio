"""Payments for service work into the books (2026-12-04): each payment the CRM takes on a job order (service.paid) is
one journal entry, booked once: the money in (cash, card or bank, e-wallet) against sales and, for a VAT-registered
company, the output VAT inside the amount. Accounts: Accounting → Default accounts."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.finance.data.models import Account, JournalEntry, TaxProfile
from modules.finance.services.ledger import Leg, post, settings as posting_settings

ACTOR = "Service work"
MONEY = {"cash": "cash_account_id", "card": "bank_account_id", "bank": "bank_account_id", "ewallet": "ewallet_account_id"}


def book(db: Session, data: dict) -> JournalEntry | None:
    number = str(data.get("number") or "")[:60]
    amount = int(data.get("amountCentavos") or 0)
    if not number or amount <= 0:
        return None
    done = db.scalar(select(JournalEntry).where(JournalEntry.source == "service", JournalEntry.reference == number))
    if done is not None:
        return done
    s = posting_settings(db)
    acc = lambda key: db.get(Account, getattr(s, key)) if getattr(s, key) else None  # noqa: E731
    profile = db.scalar(select(TaxProfile))
    vat = round(amount * 12 / 112) if profile is None or profile.regime == "vat" else 0
    legs = [Leg(acc(MONEY.get(str(data.get("method")), "cash_account_id")), debit=amount),
            Leg(acc("sales_account_id"), credit=amount - vat, description="Service sales"),
            Leg(acc("output_tax_account_id"), credit=vat, description="Output VAT")]
    on = date.fromisoformat(str(data["on"])) if data.get("on") else date.today()
    memo = f"Payment for {data.get('document') or number} ({data.get('customer') or 'customer'})"
    return post(db, on, memo[:300], legs, ACTOR, reference=number, source="service")
