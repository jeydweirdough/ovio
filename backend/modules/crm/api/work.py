"""Service work (services/work.py): appointments and job orders, switched on by the company's Appointments and
Job orders features (Personal and repair services, Health clinic)."""
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, or_, select

from modules.crm.auth.access import Access, require
from modules.crm.api.shared import Api, iso, not_found, person_out
from modules.crm.data.audit import audit
from modules.crm.auth.deps import DB, CurrentUser, SettingsDep, needs_feature
from modules.crm.data.models import Appointment, JobOrder, User
from modules.crm.services import work

appointments = APIRouter(prefix="/appointments", tags=["appointments"], dependencies=[needs_feature("appointments")])
jobs = APIRouter(prefix="/job-orders", tags=["job orders"], dependencies=[needs_feature("job_orders")])
router = APIRouter()

AView = Annotated[Access, Depends(require("appointments.view"))]
AEdit = Annotated[Access, Depends(require("appointments.edit"))]
JView = Annotated[Access, Depends(require("jobs.view"))]
JEdit = Annotated[Access, Depends(require("jobs.edit"))]
JBill = Annotated[Access, Depends(require("jobs.bill"))]


def found(db, model, key: str, what: str):
    row = db.get(model, key)
    if row is None:
        raise not_found(what)
    return row


def today(settings) -> date:
    return datetime.now(ZoneInfo(settings.org_timezone)).date()


def appointment_out(a: Appointment) -> dict:
    return {"id": a.id, "number": a.number, "companyId": a.company_id, "customerName": a.customer_name, "phone": a.phone, "service": a.service,
            "with": person_out(a.with_user), "startsAt": iso(a.starts_at), "minutes": a.minutes, "status": a.status, "notes": a.notes,
            "jobId": a.job_id, "createdBy": a.created_by}


def job_out(j: JobOrder) -> dict:
    return {"id": j.id, "number": j.number, "companyId": j.company_id, "customerName": j.customer_name, "phone": j.phone, "subject": j.subject,
            "problem": j.problem, "status": j.status, "assigned": person_out(j.assigned), "promisedOn": j.promised_on.isoformat() if j.promised_on else None,
            "lines": j.lines, "totalCentavos": j.total_centavos, "payments": j.payments, "paidCentavos": j.paid_centavos,
            "balanceCentavos": j.total_centavos - j.paid_centavos, "appointmentId": j.appointment_id, "releasedAt": iso(j.released_at),
            "next": list(work.JOB_FLOW[j.status]), "createdBy": j.created_by, "createdAt": iso(j.created_at)}


def staff(db) -> list[dict]:
    return [{"id": u.id, "name": u.full_name} for u in db.scalars(select(User).where(User.is_active).order_by(User.full_name))]


# --- appointments -------------------------------------------------------------------------------------------------


@appointments.get("")
def list_appointments(_: AView, db: DB, settings: SettingsDep, on: date | None = None, days: int = Query(7, ge=1, le=62)) -> dict:
    start = on or today(settings)
    zone = ZoneInfo(settings.org_timezone)
    lo = datetime.combine(start, datetime.min.time(), zone)
    hi = datetime.combine(date.fromordinal(start.toordinal() + days), datetime.min.time(), zone)
    rows = db.scalars(select(Appointment).where(Appointment.starts_at >= lo, Appointment.starts_at < hi).order_by(Appointment.starts_at))
    return {"from": start.isoformat(), "days": days, "items": [appointment_out(a) for a in rows], "staff": staff(db)}


class AppointmentIn(Api):
    customer_name: str = Field(min_length=1, max_length=160)
    company_id: str | None = Field(None, max_length=36)
    phone: str | None = Field(None, max_length=40)
    service: str = Field(min_length=1, max_length=200)
    with_id: str | None = Field(None, max_length=36)
    starts_at: datetime
    minutes: int = Field(30, ge=5, le=12 * 60)
    notes: str | None = Field(None, max_length=500)


def _clash(db, body: AppointmentIn, skip: str | None = None) -> None:
    if not body.with_id:
        return
    from datetime import timedelta
    end = body.starts_at + timedelta(minutes=body.minutes)
    for other in db.scalars(select(Appointment).where(Appointment.with_id == body.with_id, Appointment.status.in_(("booked", "arrived")),
                                                      Appointment.id != (skip or ""))):
        o_start = other.starts_at if other.starts_at.tzinfo else other.starts_at.replace(tzinfo=body.starts_at.tzinfo)
        if o_start < end and body.starts_at < o_start + timedelta(minutes=other.minutes):
            raise work.conflict(f"{other.with_user.full_name if other.with_user else 'They'} already have {other.number} then ({other.customer_name}).")


@appointments.post("", status_code=201)
def book(me: CurrentUser, access: AEdit, db: DB, settings: SettingsDep, body: AppointmentIn) -> dict:
    _clash(db, body)
    a = Appointment(number=work.next_number(db, Appointment, "AP", body.starts_at.date()), created_by=me.full_name, **body.model_dump())
    db.add(a)
    db.flush()
    audit(db, me, "appointment.booked", target=f"{a.number} · {a.customer_name}", target_type="appointment", target_id=a.id)
    db.commit()
    return appointment_out(a)


@appointments.put("/{appointment_id}")
def change_appointment(me: CurrentUser, access: AEdit, db: DB, appointment_id: str, body: AppointmentIn) -> dict:
    a = found(db, Appointment, appointment_id, "appointment")
    if a.status not in ("booked",):
        raise work.conflict("Only a booked appointment can be moved or changed.")
    _clash(db, body, a.id)
    for k, v in body.model_dump().items():
        setattr(a, k, v)
    audit(db, me, "appointment.changed", target=a.number, target_type="appointment", target_id=a.id)
    db.commit()
    return appointment_out(a)


class StatusIn(Api):
    status: Literal["arrived", "done", "no_show", "cancelled", "booked"]


@appointments.post("/{appointment_id}/status")
def appointment_status(me: CurrentUser, access: AEdit, db: DB, appointment_id: str, body: StatusIn) -> dict:
    a = found(db, Appointment, appointment_id, "appointment")
    work.appointment_status(a, body.status)
    audit(db, me, f"appointment.{body.status}", target=a.number, target_type="appointment", target_id=a.id)
    db.commit()
    return appointment_out(a)


# --- job orders ---------------------------------------------------------------------------------------------------


@jobs.get("")
def list_jobs(_: JView, db: DB, status: str | None = Query(None, max_length=12), q: str = Query("", max_length=80)) -> dict:
    query = select(JobOrder)
    if status == "open":
        query = query.where(JobOrder.status.in_(("received", "in_progress", "ready")))
    elif status:
        query = query.where(JobOrder.status == status)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(JobOrder.number).like(like), func.lower(JobOrder.customer_name).like(like), func.lower(JobOrder.subject).like(like)))
    rows = db.scalars(query.order_by(JobOrder.created_at.desc()).limit(200))
    return {"items": [job_out(j) for j in rows], "staff": staff(db)}


class LineIn(Api):
    description: str = Field(min_length=1, max_length=200)
    kind: Literal["labour", "part", "service"] = "service"
    quantity: int = Field(1, ge=1, le=100_000)
    unit_price_centavos: int = Field(ge=0, le=10**11)


class JobIn(Api):
    customer_name: str = Field(min_length=1, max_length=160)
    company_id: str | None = Field(None, max_length=36)
    phone: str | None = Field(None, max_length=40)
    subject: str = Field(min_length=1, max_length=200)
    problem: str | None = Field(None, max_length=1000)
    assigned_id: str | None = Field(None, max_length=36)
    promised_on: date | None = None
    appointment_id: str | None = Field(None, max_length=36)
    lines: list[LineIn] = Field(default_factory=list, max_length=200)


def _apply(j: JobOrder, body: JobIn) -> None:
    data = body.model_dump(exclude={"lines"})
    for k, v in data.items():
        setattr(j, k, v)
    j.lines = [ln.model_dump(by_alias=True) for ln in body.lines]
    j.total_centavos = work.total_of(j.lines)
    if j.total_centavos < j.paid_centavos:
        raise work.conflict("The lines come to less than what was already paid.")


@jobs.post("", status_code=201)
def open_job(me: CurrentUser, access: JEdit, db: DB, settings: SettingsDep, body: JobIn) -> dict:
    j = JobOrder(number=work.next_number(db, JobOrder, "JO", today(settings)), created_by=me.full_name, lines=[], payments=[], paid_centavos=0, total_centavos=0)
    _apply(j, body)
    db.add(j)
    db.flush()
    if j.appointment_id and (a := db.get(Appointment, j.appointment_id)) is not None:
        a.job_id = j.id
    audit(db, me, "job_order.opened", target=f"{j.number} · {j.customer_name}", target_type="job_order", target_id=j.id)
    db.commit()
    return job_out(j)


@jobs.get("/{job_id}")
def read_job(_: JView, db: DB, job_id: str) -> dict:
    return job_out(found(db, JobOrder, job_id, "job order"))


@jobs.put("/{job_id}")
def change_job(me: CurrentUser, access: JEdit, db: DB, job_id: str, body: JobIn) -> dict:
    j = found(db, JobOrder, job_id, "job order")
    if j.status in ("released", "cancelled"):
        raise work.conflict(f"This job order is {j.status}.")
    _apply(j, body)
    audit(db, me, "job_order.changed", target=j.number, target_type="job_order", target_id=j.id)
    db.commit()
    return job_out(j)


class MoveIn(Api):
    to: Literal["in_progress", "ready", "released", "cancelled"]


@jobs.post("/{job_id}/move")
def move_job(me: CurrentUser, access: JEdit, db: DB, job_id: str, body: MoveIn) -> dict:
    j = found(db, JobOrder, job_id, "job order")
    work.move(j, body.to)
    audit(db, me, f"job_order.{body.to}", target=j.number, target_type="job_order", target_id=j.id)
    db.commit()
    return job_out(j)


class PayIn(Api):
    method: Literal["cash", "card", "ewallet", "bank"] = "cash"
    amount_centavos: int = Field(ge=1, le=10**11)
    reference: str | None = Field(None, max_length=60)
    on: date | None = None


@jobs.post("/{job_id}/payments")
def pay_job(me: CurrentUser, access: JBill, db: DB, settings: SettingsDep, job_id: str, body: PayIn) -> dict:
    j = found(db, JobOrder, job_id, "job order")
    p = work.pay(db, j, on=body.on or today(settings), method=body.method, amount=body.amount_centavos, reference=body.reference,
                 by=me.full_name, slug=getattr(settings, "company", None))
    audit(db, me, "job_order.paid", target=f"{j.number} · {p['amountCentavos'] / 100:,.2f}", target_type="job_order", target_id=j.id)
    db.commit()
    return job_out(j)


router.include_router(appointments)
router.include_router(jobs)
