"""Service work (2026-12-04, owner: finish the service kinds): appointments and job orders.

A job order goes received → in progress → ready → released (or cancelled before it's paid). Its lines are what was
done (labour, parts, services), priced on the order; payments are taken any time before release, and the order is
released only once paid in full. Each payment is told to Finance (service.paid), which books it as a sale paid in
cash, by card, e-wallet or bank transfer.
"""
from datetime import UTC, date, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from modules.crm.links import business_events
from modules.crm.data.models import Appointment, JobOrder

JOB_FLOW = {"received": ("in_progress", "cancelled"), "in_progress": ("ready", "cancelled"), "ready": ("released", "in_progress"),
            "released": (), "cancelled": ()}
METHODS = {"cash": "Cash", "card": "Card", "ewallet": "E-wallet", "bank": "Bank transfer"}


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def next_number(db: Session, model, prefix: str, on: date) -> str:
    head = f"{prefix}-{on:%Y%m}-"
    last = db.scalar(select(func.max(model.number)).where(model.number.like(f"{head}%")))
    return f"{head}{(int(last.rsplit('-', 1)[1]) + 1 if last else 1):04d}"


def total_of(lines: list[dict]) -> int:
    return sum(int(ln["quantity"]) * int(ln["unitPriceCentavos"]) for ln in lines)


def move(job: JobOrder, to: str) -> None:
    if to not in JOB_FLOW[job.status]:
        raise conflict(f"A job order that is {job.status.replace('_', ' ')} can't be marked {to.replace('_', ' ')}.")
    if to == "cancelled" and job.paid_centavos:
        raise conflict("This job order has payments. Refund them in Finance before cancelling it.")
    if to == "released" and job.paid_centavos < job.total_centavos:
        raise conflict("It isn't fully paid yet. Take the payment, then release it.")
    job.status = to
    if to == "released":
        job.released_at = datetime.now(UTC)


def pay(db: Session, doc, *, on: date, method: str, amount: int, reference: str | None, by: str, slug: str | None, kind: str = "job_order",
        closed: tuple[str, ...] = ("released", "cancelled")) -> dict:
    """A payment on any billed record (a job order, a stay, an enrollment, a project bill), told to Finance."""
    state = getattr(doc, "status", None)
    if state in closed:
        raise conflict(f"This is {state.replace('_', ' ')}: no more payments.")
    if amount <= 0 or amount > doc.total_centavos - doc.paid_centavos:
        raise conflict(f"There is {(doc.total_centavos - doc.paid_centavos) / 100:,.2f} left to pay.")
    payment = {"no": len(doc.payments) + 1, "on": on.isoformat(), "method": method, "amountCentavos": amount, "reference": reference, "by": by}
    doc.payments = [*doc.payments, payment]
    doc.paid_centavos += amount
    business_events.emit(db, slug, "service.paid", {"number": f"{doc.number}/{payment['no']}", "document": doc.number, "kind": kind,
                                                    "customer": doc.customer_name, "on": payment["on"], "method": method, "amountCentavos": amount})
    return payment


def appointment_status(a: Appointment, to: str) -> None:
    allowed = {"booked": ("arrived", "no_show", "cancelled"), "arrived": ("done", "cancelled"), "done": (), "no_show": ("booked",), "cancelled": ("booked",)}
    if to not in allowed[a.status]:
        raise conflict(f"A {a.status.replace('_', ' ')} appointment can't be marked {to.replace('_', ' ')}.")
    a.status = to
