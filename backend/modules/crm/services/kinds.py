"""The service kinds' own rules (2026-12-04, owner: finish the service kinds). Payments on any billed record go
through services/work.py pay, which tells Finance (service.paid).

- Hotel: a stay holds a room from the day it arrives to the day it leaves (a room is never booked twice for a
  night); its nights at the room's rate, and any extras, are its lines. Checked out only once paid.
- School: a student is enrolled once per term and program; the fees are the lines, the balance the statement.
- Professional services: time is logged on a project; a bill takes the unbilled hours (hourly), a month's retainer,
  or an amount of the fixed fee.
- Lending: a loan's schedule (flat or diminishing balance) is worked out on release; payments go to interest first,
  then principal, installment by installment. Finance hears the release (loan.released) and each payment (loan.paid).
"""
import calendar
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.crm.links import business_events
from modules.crm.data.models import Loan, Project, ProjectBill, Stay, TimeEntry
from modules.crm.services.work import conflict, next_number, total_of


# --- hotel ----------------------------------------------------------------------------------------------------------


def nights(arrives: date, leaves: date) -> int:
    return (leaves - arrives).days


def room_free(db: Session, room_id: str, arrives: date, leaves: date, skip: str | None = None) -> None:
    if leaves <= arrives:
        raise conflict("The stay must leave at least a day after it arrives.")
    other = db.scalar(select(Stay).where(Stay.room_id == room_id, Stay.status.in_(("booked", "checked_in")), Stay.id != (skip or ""),
                                         Stay.arrives_on < leaves, Stay.leaves_on > arrives))
    if other is not None:
        raise conflict(f"The room is taken by {other.number} ({other.customer_name}) from {other.arrives_on:%d %b} to {other.leaves_on:%d %b}.")


def stay_lines(stay: Stay, extras: list[dict]) -> list[dict]:
    n = nights(stay.arrives_on, stay.leaves_on)
    room = {"description": f"{stay.room.name} ({stay.room.room_type}), {n} night{'s' if n != 1 else ''}", "kind": "room", "quantity": n,
            "unitPriceCentavos": stay.room.rate_centavos}
    return [room, *extras]


STAY_FLOW = {"booked": ("checked_in", "cancelled"), "checked_in": ("checked_out",), "checked_out": (), "cancelled": ()}


def move_stay(stay: Stay, to: str, today: date) -> None:
    if to not in STAY_FLOW[stay.status]:
        raise conflict(f"A stay that is {stay.status.replace('_', ' ')} can't be {to.replace('_', ' ')}.")
    if to == "checked_in" and today < stay.arrives_on:
        raise conflict(f"The guest arrives on {stay.arrives_on:%d %b %Y}.")
    if to == "checked_out" and stay.paid_centavos < stay.total_centavos:
        raise conflict("The bill isn't fully paid yet. Take the payment, then check the guest out.")
    if to == "cancelled" and stay.paid_centavos:
        raise conflict("This stay has payments. Refund them in Finance before cancelling it.")
    stay.status = to


# --- professional services ------------------------------------------------------------------------------------------


def bill_project(db: Session, project: Project, *, on: date, by: str, amount: int | None, month: str | None) -> ProjectBill:
    if project.billing == "hourly":
        entries = list(db.scalars(select(TimeEntry).where(TimeEntry.project_id == project.id, TimeEntry.bill_id.is_(None), TimeEntry.worked_on <= on)))
        if not entries:
            raise conflict("There is no unbilled time on this project.")
        by_person: dict[str, int] = {}
        for e in entries:
            by_person[e.person] = by_person.get(e.person, 0) + e.minutes
        lines = [{"description": f"{who}: {m / 60:g} hours", "kind": "hours", "quantity": 1, "unitPriceCentavos": round(m * project.rate_centavos / 60)}
                 for who, m in sorted(by_person.items())]
    elif project.billing == "retainer":
        label = month or f"{on:%B %Y}"
        if any(ln.get("description") == f"Retainer, {label}" for b in db.scalars(select(ProjectBill).where(ProjectBill.project_id == project.id)) for ln in b.lines):
            raise conflict(f"The retainer for {label} is already billed.")
        lines = [{"description": f"Retainer, {label}", "kind": "retainer", "quantity": 1, "unitPriceCentavos": project.rate_centavos}]
        entries = []
    else:
        billed = sum(b.total_centavos for b in db.scalars(select(ProjectBill).where(ProjectBill.project_id == project.id)))
        left = project.rate_centavos - billed
        amount = left if amount is None else amount
        if amount <= 0 or amount > left:
            raise conflict(f"There is {left / 100:,.2f} of the fixed fee left to bill.")
        lines = [{"description": f"{project.name}: fixed fee" + (" (part)" if amount < project.rate_centavos else ""), "kind": "fee", "quantity": 1,
                  "unitPriceCentavos": amount}]
        entries = []
    bill = ProjectBill(number=next_number(db, ProjectBill, "BL", on), project_id=project.id, billed_on=on, customer_name=project.client_name,
                       lines=lines, total_centavos=total_of(lines), payments=[], paid_centavos=0, created_by=by)
    db.add(bill)
    db.flush()
    for e in entries:
        e.bill_id = bill.id
    return bill


# --- lending --------------------------------------------------------------------------------------------------------


def add_months(on: date, months: int) -> date:
    y, m = divmod(on.month - 1 + months, 12)
    year, month = on.year + y, m + 1
    return date(year, month, min(on.day, calendar.monthrange(year, month)[1]))


def schedule_of(principal: int, rate_bp: int, months: int, method: str, released: date) -> list[dict]:
    r = rate_bp / 10_000
    rows, left = [], principal
    if method == "flat":
        interest = round(principal * r)
        each = principal // months
        for k in range(1, months + 1):
            p = each if k < months else principal - each * (months - 1)
            rows.append((p, interest))
    else:
        payment = principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months)
        for k in range(1, months + 1):
            interest = round(left * r)
            p = left if k == months else round(payment - interest)
            left -= p
            rows.append((p, interest))
    return [{"no": k, "dueOn": add_months(released, k).isoformat(), "principalCentavos": p, "interestCentavos": i,
             "paidPrincipalCentavos": 0, "paidInterestCentavos": 0} for k, (p, i) in enumerate(rows, 1)]


def release(db: Session, loan: Loan, *, on: date, method: str, slug: str | None) -> None:
    if loan.status != "applied":
        raise conflict(f"This loan is {loan.status}.")
    loan.status, loan.released_on, loan.release_method = "released", on, method
    loan.schedule = schedule_of(loan.principal_centavos, loan.monthly_rate_bp, loan.term_months, loan.method, on)
    business_events.emit(db, slug, "loan.released", {"number": loan.number, "borrower": loan.borrower, "on": on.isoformat(), "method": method,
                                                     "principalCentavos": loan.principal_centavos})


def owed(loan: Loan) -> int:
    return sum(r["principalCentavos"] + r["interestCentavos"] - r["paidPrincipalCentavos"] - r["paidInterestCentavos"] for r in loan.schedule)


def pay_loan(db: Session, loan: Loan, *, on: date, method: str, amount: int, reference: str | None, by: str, slug: str | None) -> dict:
    if loan.status != "released":
        raise conflict("Only a released loan takes payments.")
    if amount <= 0 or amount > owed(loan):
        raise conflict(f"There is {owed(loan) / 100:,.2f} left on this loan.")
    left, to_interest, to_principal, rows = amount, 0, 0, [dict(r) for r in loan.schedule]
    for r in rows:
        take = min(left, r["interestCentavos"] - r["paidInterestCentavos"])
        r["paidInterestCentavos"] += take
        to_interest += take
        left -= take
        take = min(left, r["principalCentavos"] - r["paidPrincipalCentavos"])
        r["paidPrincipalCentavos"] += take
        to_principal += take
        left -= take
        if left == 0:
            break
    loan.schedule = rows
    loan.paid_interest_centavos += to_interest
    loan.paid_principal_centavos += to_principal
    payment = {"no": len(loan.payments) + 1, "on": on.isoformat(), "method": method, "amountCentavos": amount, "interestCentavos": to_interest,
               "principalCentavos": to_principal, "reference": reference, "by": by}
    loan.payments = [*loan.payments, payment]
    if owed(loan) == 0:
        loan.status = "closed"
    business_events.emit(db, slug, "loan.paid", {"number": f"{loan.number}/{payment['no']}", "loan": loan.number, "borrower": loan.borrower,
                                                 "on": payment["on"], "method": method, "principalCentavos": to_principal, "interestCentavos": to_interest})
    return payment
