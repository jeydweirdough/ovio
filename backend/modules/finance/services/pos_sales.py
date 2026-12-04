"""Counter sales into the books (2026-12-04): when a cashier closes a shift in Inventory (pos.shift_closed), one journal
entry books it: the money in (cash, card, e-wallet) against sales and output VAT, and the cost of what was sold
against inventory. Booked once per shift (its number is the reference). The accounts are Accounting → Default
accounts: cash, bank (card), e-wallet, sales, output VAT, cost of goods sold and inventory."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.finance.data.models import Account, JournalEntry
from modules.finance.services.ledger import Leg, post, settings as posting_settings

ACTOR = "Point of sale"


def book(db: Session, data: dict) -> JournalEntry | None:
    number = str(data.get("number") or "")[:60]
    if not number:
        return None
    done = db.scalar(select(JournalEntry).where(JournalEntry.source == "pos", JournalEntry.reference == number))
    if done is not None:
        return done
    s = posting_settings(db)
    acc = lambda key: db.get(Account, getattr(s, key)) if getattr(s, key) else None  # noqa: E731
    money = [("cash_account_id", int(data.get("cashCentavos") or 0)), ("bank_account_id", int(data.get("cardCentavos") or 0)),
             ("ewallet_account_id", int(data.get("ewalletCentavos") or 0))]
    legs = [Leg(acc(key), debit=amount, description="Counter sales") for key, amount in money if amount]
    legs += [Leg(acc("sales_account_id"), credit=int(data.get("netCentavos") or 0), description="Counter sales"),
             Leg(acc("output_tax_account_id"), credit=int(data.get("vatCentavos") or 0), description="Output VAT")]
    cost = int(data.get("costCentavos") or 0)
    if cost:
        legs += [Leg(acc("cogs_account_id"), debit=cost, description="Cost of goods sold"), Leg(acc("inventory_account_id"), credit=cost)]
    on = date.fromisoformat(str(data.get("closedOn"))) if data.get("closedOn") else date.today()
    short = int(data.get("shortCentavos") or 0)
    memo = f"Counter sales, shift {number} ({data.get('warehouse') or 'store'})" + (f"; drawer {'short' if short > 0 else 'over'} by {abs(short) / 100:,.2f}" if short else "")
    return post(db, on, memo[:300], legs, ACTOR, reference=number, source="pos")
