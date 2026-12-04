"""The service kinds' screens' API (services/kinds.py): hotel rooms and stays, students and enrollments, projects with
time and bills, and loans. Each part is switched on by its own feature (rooms, enrollment, projects, loans)."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, or_, select

from modules.crm.auth.access import Access, require
from modules.crm.api.shared import Api, iso
from modules.crm.api.work import found, today
from modules.crm.data.audit import audit
from modules.crm.auth.deps import DB, CurrentUser, SettingsDep, needs_feature
from modules.crm.data.models import Enrollment, Loan, Project, ProjectBill, Room, Stay, Student, TimeEntry
from modules.crm.services import kinds, work

router = APIRouter()
hotel = APIRouter(prefix="/hotel", tags=["hotel"], dependencies=[needs_feature("rooms")])
school = APIRouter(prefix="/school", tags=["school"], dependencies=[needs_feature("enrollment")])
projects = APIRouter(prefix="/projects", tags=["projects"], dependencies=[needs_feature("projects")])
loans = APIRouter(prefix="/loans", tags=["loans"], dependencies=[needs_feature("loans")])


def may(p: str):
    return Annotated[Access, Depends(require(p))]


class LineIn(Api):
    description: str = Field(min_length=1, max_length=200)
    kind: str = Field("extra", max_length=20)
    quantity: int = Field(1, ge=1, le=100_000)
    unit_price_centavos: int = Field(ge=0, le=10**11)


class PayIn(Api):
    method: Literal["cash", "card", "ewallet", "bank"] = "cash"
    amount_centavos: int = Field(ge=1, le=10**11)
    reference: str | None = Field(None, max_length=60)
    on: date | None = None


def billed_out(d) -> dict:
    return {"id": d.id, "number": d.number, "customerName": d.customer_name, "phone": d.phone, "lines": d.lines, "totalCentavos": d.total_centavos,
            "payments": d.payments, "paidCentavos": d.paid_centavos, "balanceCentavos": d.total_centavos - d.paid_centavos,
            "createdBy": d.created_by, "createdAt": iso(d.created_at)}


def take_payment(db, settings, me, doc, body: PayIn, kind: str, closed: tuple[str, ...]) -> None:
    p = work.pay(db, doc, on=body.on or today(settings), method=body.method, amount=body.amount_centavos, reference=body.reference,
                 by=me.full_name, slug=getattr(settings, "company", None), kind=kind, closed=closed)
    audit(db, me, f"{kind}.paid", target=f"{doc.number} · {p['amountCentavos'] / 100:,.2f}", target_type=kind, target_id=doc.id)
    db.commit()


# --- hotel ----------------------------------------------------------------------------------------------------------


def room_out(r: Room) -> dict:
    return {"id": r.id, "name": r.name, "roomType": r.room_type, "rateCentavos": r.rate_centavos, "isActive": r.is_active}


def stay_out(s: Stay) -> dict:
    return billed_out(s) | {"room": room_out(s.room), "arrivesOn": s.arrives_on.isoformat(), "leavesOn": s.leaves_on.isoformat(),
                            "nights": kinds.nights(s.arrives_on, s.leaves_on), "guests": s.guests, "status": s.status, "next": list(kinds.STAY_FLOW[s.status])}


@hotel.get("")
def front_desk(_: may("rooms.view"), db: DB, settings: SettingsDep, on: date | None = None) -> dict:
    day = on or today(settings)
    rooms = list(db.scalars(select(Room).order_by(Room.name)))
    stays = list(db.scalars(select(Stay).where(Stay.status.in_(("booked", "checked_in")), Stay.leaves_on >= day).order_by(Stay.arrives_on)))
    tonight = {s.room_id: s for s in stays if s.arrives_on <= day < s.leaves_on}
    return {"on": day.isoformat(), "rooms": [room_out(r) | {"stay": stay_out(tonight[r.id]) if r.id in tonight else None} for r in rooms],
            "upcoming": [stay_out(s) for s in stays], "arriving": sum(1 for s in stays if s.arrives_on == day and s.status == "booked"),
            "leaving": sum(1 for s in stays if s.leaves_on == day and s.status == "checked_in")}


class RoomIn(Api):
    name: str = Field(min_length=1, max_length=60)
    room_type: str = Field("Standard", min_length=1, max_length=60)
    rate_centavos: int = Field(ge=0, le=10**10)
    is_active: bool = True


@hotel.post("/rooms", status_code=201)
def add_room(me: CurrentUser, access: may("rooms.edit"), db: DB, body: RoomIn) -> dict:
    if db.scalar(select(Room.id).where(func.lower(Room.name) == body.name.lower())):
        raise work.conflict("There is already a room by that name.")
    r = Room(**body.model_dump())
    db.add(r)
    db.flush()
    audit(db, me, "room.added", target=r.name, target_type="room", target_id=r.id)
    db.commit()
    return room_out(r)


@hotel.put("/rooms/{room_id}")
def change_room(me: CurrentUser, access: may("rooms.edit"), db: DB, room_id: str, body: RoomIn) -> dict:
    r = found(db, Room, room_id, "room")
    for k, v in body.model_dump().items():
        setattr(r, k, v)
    audit(db, me, "room.changed", target=r.name, target_type="room", target_id=r.id)
    db.commit()
    return room_out(r)


class StayIn(Api):
    customer_name: str = Field(min_length=1, max_length=160)
    phone: str | None = Field(None, max_length=40)
    room_id: str = Field(max_length=36)
    arrives_on: date
    leaves_on: date
    guests: int = Field(1, ge=1, le=50)
    extras: list[LineIn] = Field(default_factory=list, max_length=100)


def _fill_stay(db, s: Stay, body: StayIn) -> None:
    room = found(db, Room, body.room_id, "room")
    if not room.is_active:
        raise work.conflict("This room is switched off.")
    kinds.room_free(db, room.id, body.arrives_on, body.leaves_on, s.id)
    s.customer_name, s.phone, s.room_id, s.room, s.arrives_on, s.leaves_on, s.guests = body.customer_name, body.phone, room.id, room, body.arrives_on, body.leaves_on, body.guests
    s.lines = kinds.stay_lines(s, [x.model_dump(by_alias=True) for x in body.extras])
    s.total_centavos = work.total_of(s.lines)
    if s.total_centavos < s.paid_centavos:
        raise work.conflict("The bill comes to less than what was already paid.")


@hotel.post("/stays", status_code=201)
def book_stay(me: CurrentUser, access: may("rooms.edit"), db: DB, body: StayIn) -> dict:
    s = Stay(number=work.next_number(db, Stay, "ST", body.arrives_on), created_by=me.full_name, payments=[], paid_centavos=0)
    _fill_stay(db, s, body)
    db.add(s)
    db.flush()
    audit(db, me, "stay.booked", target=f"{s.number} · {s.customer_name}", target_type="stay", target_id=s.id)
    db.commit()
    return stay_out(s)


@hotel.get("/stays/{stay_id}")
def read_stay(_: may("rooms.view"), db: DB, stay_id: str) -> dict:
    return stay_out(found(db, Stay, stay_id, "stay"))


@hotel.put("/stays/{stay_id}")
def change_stay(me: CurrentUser, access: may("rooms.edit"), db: DB, stay_id: str, body: StayIn) -> dict:
    s = found(db, Stay, stay_id, "stay")
    if s.status not in ("booked", "checked_in"):
        raise work.conflict(f"This stay is {s.status.replace('_', ' ')}.")
    _fill_stay(db, s, body)
    audit(db, me, "stay.changed", target=s.number, target_type="stay", target_id=s.id)
    db.commit()
    return stay_out(s)


class StayMove(Api):
    to: Literal["checked_in", "checked_out", "cancelled"]


@hotel.post("/stays/{stay_id}/move")
def move_stay(me: CurrentUser, access: may("rooms.edit"), db: DB, settings: SettingsDep, stay_id: str, body: StayMove) -> dict:
    s = found(db, Stay, stay_id, "stay")
    kinds.move_stay(s, body.to, today(settings))
    audit(db, me, f"stay.{body.to}", target=s.number, target_type="stay", target_id=s.id)
    db.commit()
    return stay_out(s)


@hotel.post("/stays/{stay_id}/payments")
def pay_stay(me: CurrentUser, access: may("rooms.bill"), db: DB, settings: SettingsDep, stay_id: str, body: PayIn) -> dict:
    s = found(db, Stay, stay_id, "stay")
    take_payment(db, settings, me, s, body, "stay", ("checked_out", "cancelled"))
    return stay_out(s)


# --- school ---------------------------------------------------------------------------------------------------------


def student_out(s: Student) -> dict:
    return {"id": s.id, "number": s.number, "name": s.name, "level": s.level, "guardian": s.guardian, "phone": s.phone, "email": s.email, "isActive": s.is_active}


def enrollment_out(e: Enrollment) -> dict:
    return billed_out(e) | {"student": student_out(e.student), "term": e.term, "program": e.program, "status": e.status}


@school.get("/students")
def students(_: may("school.view"), db: DB, q: str = Query("", max_length=80)) -> dict:
    query = select(Student)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(Student.name).like(like), func.lower(Student.number).like(like)))
    rows = list(db.scalars(query.order_by(Student.name).limit(300)))
    owed = dict(db.execute(select(Enrollment.student_id, func.sum(Enrollment.total_centavos - Enrollment.paid_centavos))
                           .where(Enrollment.status == "enrolled").group_by(Enrollment.student_id)).all())
    return {"items": [student_out(s) | {"balanceCentavos": int(owed.get(s.id) or 0)} for s in rows]}


class StudentIn(Api):
    name: str = Field(min_length=1, max_length=160)
    level: str | None = Field(None, max_length=60)
    guardian: str | None = Field(None, max_length=160)
    phone: str | None = Field(None, max_length=40)
    email: str | None = Field(None, max_length=160)
    is_active: bool = True


@school.post("/students", status_code=201)
def add_student(me: CurrentUser, access: may("school.edit"), db: DB, settings: SettingsDep, body: StudentIn) -> dict:
    s = Student(number=work.next_number(db, Student, "SN", today(settings)), **body.model_dump())
    db.add(s)
    db.flush()
    audit(db, me, "student.added", target=f"{s.number} · {s.name}", target_type="student", target_id=s.id)
    db.commit()
    return student_out(s)


@school.get("/students/{student_id}")
def read_student(_: may("school.view"), db: DB, student_id: str) -> dict:
    s = found(db, Student, student_id, "student")
    rows = db.scalars(select(Enrollment).where(Enrollment.student_id == s.id).order_by(Enrollment.created_at.desc()))
    return student_out(s) | {"enrollments": [enrollment_out(e) for e in rows]}


@school.put("/students/{student_id}")
def change_student(me: CurrentUser, access: may("school.edit"), db: DB, student_id: str, body: StudentIn) -> dict:
    s = found(db, Student, student_id, "student")
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    audit(db, me, "student.changed", target=s.number, target_type="student", target_id=s.id)
    db.commit()
    return student_out(s)


class EnrollIn(Api):
    student_id: str = Field(max_length=36)
    term: str = Field(min_length=1, max_length=40)
    program: str = Field(min_length=1, max_length=120)
    fees: list[LineIn] = Field(min_length=1, max_length=100)


@school.post("/enrollments", status_code=201)
def enroll(me: CurrentUser, access: may("school.edit"), db: DB, settings: SettingsDep, body: EnrollIn) -> dict:
    s = found(db, Student, body.student_id, "student")
    if db.scalar(select(Enrollment.id).where(Enrollment.student_id == s.id, Enrollment.term == body.term, Enrollment.program == body.program)):
        raise work.conflict(f"{s.name} is already enrolled in {body.program} for {body.term}.")
    lines = [x.model_dump(by_alias=True) for x in body.fees]
    e = Enrollment(number=work.next_number(db, Enrollment, "EN", today(settings)), student_id=s.id, student=s, term=body.term, program=body.program,
                   customer_name=s.guardian or s.name, phone=s.phone, lines=lines, total_centavos=work.total_of(lines), payments=[], paid_centavos=0,
                   created_by=me.full_name)
    db.add(e)
    db.flush()
    audit(db, me, "enrollment.made", target=f"{e.number} · {s.name}", target_type="enrollment", target_id=e.id)
    db.commit()
    return enrollment_out(e)


@school.get("/enrollments")
def enrollments(_: may("school.view"), db: DB, term: str | None = Query(None, max_length=40), owing: bool = False) -> dict:
    query = select(Enrollment).where(Enrollment.status == "enrolled")
    if term:
        query = query.where(Enrollment.term == term)
    if owing:
        query = query.where(Enrollment.paid_centavos < Enrollment.total_centavos)
    rows = list(db.scalars(query.order_by(Enrollment.created_at.desc()).limit(500)))
    terms = [t for (t,) in db.execute(select(Enrollment.term).distinct().order_by(Enrollment.term.desc()))]
    return {"items": [enrollment_out(e) for e in rows], "terms": terms}


@school.get("/enrollments/{enrollment_id}")
def read_enrollment(_: may("school.view"), db: DB, enrollment_id: str) -> dict:
    return enrollment_out(found(db, Enrollment, enrollment_id, "enrollment"))


@school.post("/enrollments/{enrollment_id}/withdraw")
def withdraw(me: CurrentUser, access: may("school.edit"), db: DB, enrollment_id: str) -> dict:
    e = found(db, Enrollment, enrollment_id, "enrollment")
    if e.status != "enrolled":
        raise work.conflict("Already withdrawn.")
    e.status = "withdrawn"
    audit(db, me, "enrollment.withdrawn", target=e.number, target_type="enrollment", target_id=e.id)
    db.commit()
    return enrollment_out(e)


@school.post("/enrollments/{enrollment_id}/payments")
def pay_enrollment(me: CurrentUser, access: may("school.bill"), db: DB, settings: SettingsDep, enrollment_id: str, body: PayIn) -> dict:
    e = found(db, Enrollment, enrollment_id, "enrollment")
    take_payment(db, settings, me, e, body, "enrollment", ("withdrawn",))
    return enrollment_out(e)


# --- professional services ------------------------------------------------------------------------------------------


def project_out(db, p: Project) -> dict:
    unbilled = db.scalar(select(func.coalesce(func.sum(TimeEntry.minutes), 0)).where(TimeEntry.project_id == p.id, TimeEntry.bill_id.is_(None))) or 0
    billed = db.scalar(select(func.coalesce(func.sum(ProjectBill.total_centavos), 0)).where(ProjectBill.project_id == p.id)) or 0
    paid = db.scalar(select(func.coalesce(func.sum(ProjectBill.paid_centavos), 0)).where(ProjectBill.project_id == p.id)) or 0
    return {"id": p.id, "number": p.number, "companyId": p.company_id, "clientName": p.client_name, "name": p.name, "billing": p.billing,
            "rateCentavos": p.rate_centavos, "status": p.status, "unbilledMinutes": int(unbilled), "billedCentavos": int(billed), "paidCentavos": int(paid)}


def bill_out(b: ProjectBill) -> dict:
    return billed_out(b) | {"projectId": b.project_id, "projectName": b.project.name, "billedOn": b.billed_on.isoformat()}


@projects.get("")
def list_projects(_: may("projects.view"), db: DB, status: str = Query("active", max_length=10)) -> dict:
    query = select(Project)
    if status != "all":
        query = query.where(Project.status == status)
    return {"items": [project_out(db, p) for p in db.scalars(query.order_by(Project.created_at.desc()).limit(300))]}


class ProjectIn(Api):
    client_name: str = Field(min_length=1, max_length=160)
    company_id: str | None = Field(None, max_length=36)
    name: str = Field(min_length=1, max_length=160)
    billing: Literal["hourly", "retainer", "fixed"] = "hourly"
    rate_centavos: int = Field(ge=0, le=10**11)
    status: Literal["active", "done"] = "active"


@projects.post("", status_code=201)
def add_project(me: CurrentUser, access: may("projects.edit"), db: DB, settings: SettingsDep, body: ProjectIn) -> dict:
    p = Project(number=work.next_number(db, Project, "PR", today(settings)), created_by=me.full_name, **body.model_dump())
    db.add(p)
    db.flush()
    audit(db, me, "project.added", target=f"{p.number} · {p.name}", target_type="project", target_id=p.id)
    db.commit()
    return project_out(db, p)


@projects.get("/{project_id}")
def read_project(_: may("projects.view"), db: DB, project_id: str) -> dict:
    p = found(db, Project, project_id, "project")
    time = db.scalars(select(TimeEntry).where(TimeEntry.project_id == p.id).order_by(TimeEntry.worked_on.desc()).limit(300))
    bills = db.scalars(select(ProjectBill).where(ProjectBill.project_id == p.id).order_by(ProjectBill.billed_on.desc()))
    return project_out(db, p) | {"time": [{"id": t.id, "person": t.person, "workedOn": t.worked_on.isoformat(), "minutes": t.minutes, "note": t.note,
                                           "billed": t.bill_id is not None} for t in time],
                                 "bills": [bill_out(b) for b in bills]}


@projects.put("/{project_id}")
def change_project(me: CurrentUser, access: may("projects.edit"), db: DB, project_id: str, body: ProjectIn) -> dict:
    p = found(db, Project, project_id, "project")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    audit(db, me, "project.changed", target=p.number, target_type="project", target_id=p.id)
    db.commit()
    return project_out(db, p)


class TimeIn(Api):
    worked_on: date
    minutes: int = Field(ge=1, le=24 * 60)
    note: str | None = Field(None, max_length=300)


@projects.post("/{project_id}/time", status_code=201)
def log_time(me: CurrentUser, access: may("projects.time"), db: DB, project_id: str, body: TimeIn) -> dict:
    p = found(db, Project, project_id, "project")
    if p.status != "active":
        raise work.conflict("This project is done.")
    t = TimeEntry(project_id=p.id, user_id=me.id, person=me.full_name, **body.model_dump())
    db.add(t)
    db.commit()
    return read_project(access, db, p.id)


@projects.delete("/{project_id}/time/{entry_id}")
def remove_time(me: CurrentUser, access: may("projects.time"), db: DB, project_id: str, entry_id: str) -> dict:
    t = found(db, TimeEntry, entry_id, "time entry")
    if t.project_id != project_id or t.bill_id:
        raise work.conflict("Billed time stays.")
    if t.user_id != me.id and not access.can("projects.edit"):
        raise work.conflict("Only who logged it, or someone who edits projects, removes it.")
    db.delete(t)
    db.commit()
    return read_project(access, db, project_id)


class BillIn(Api):
    on: date | None = None
    amount_centavos: int | None = Field(None, ge=1, le=10**11)
    month: str | None = Field(None, max_length=30)


@projects.post("/{project_id}/bills", status_code=201)
def bill(me: CurrentUser, access: may("projects.bill"), db: DB, settings: SettingsDep, project_id: str, body: BillIn) -> dict:
    p = found(db, Project, project_id, "project")
    b = kinds.bill_project(db, p, on=body.on or today(settings), by=me.full_name, amount=body.amount_centavos, month=body.month)
    audit(db, me, "project.billed", target=f"{b.number} · {b.total_centavos / 100:,.2f}", target_type="project_bill", target_id=b.id)
    db.commit()
    return bill_out(b)


@projects.post("/bills/{bill_id}/payments")
def pay_bill(me: CurrentUser, access: may("projects.bill"), db: DB, settings: SettingsDep, bill_id: str, body: PayIn) -> dict:
    b = found(db, ProjectBill, bill_id, "bill")
    take_payment(db, settings, me, b, body, "project_bill", ())
    return bill_out(b)


# --- lending --------------------------------------------------------------------------------------------------------


def loan_out(n: Loan) -> dict:
    return {"id": n.id, "number": n.number, "companyId": n.company_id, "borrower": n.borrower, "phone": n.phone, "principalCentavos": n.principal_centavos,
            "monthlyRateBp": n.monthly_rate_bp, "termMonths": n.term_months, "method": n.method, "status": n.status,
            "releasedOn": n.released_on.isoformat() if n.released_on else None, "schedule": n.schedule, "payments": n.payments,
            "paidPrincipalCentavos": n.paid_principal_centavos, "paidInterestCentavos": n.paid_interest_centavos, "owedCentavos": kinds.owed(n),
            "preview": kinds.schedule_of(n.principal_centavos, n.monthly_rate_bp, n.term_months, n.method, n.released_on or date.today()) if n.status == "applied" else None,
            "createdBy": n.created_by}


@loans.get("")
def list_loans(_: may("loans.view"), db: DB, settings: SettingsDep, status: str = Query("open", max_length=10)) -> dict:
    query = select(Loan)
    if status == "open":
        query = query.where(Loan.status.in_(("applied", "released")))
    elif status != "all":
        query = query.where(Loan.status == status)
    rows = [loan_out(n) for n in db.scalars(query.order_by(Loan.created_at.desc()).limit(300))]
    day = today(settings).isoformat()
    for r in rows:
        r["overdueCentavos"] = sum(x["principalCentavos"] + x["interestCentavos"] - x["paidPrincipalCentavos"] - x["paidInterestCentavos"]
                                   for x in r["schedule"] if x["dueOn"] < day)
    return {"items": rows}


class LoanIn(Api):
    borrower: str = Field(min_length=1, max_length=160)
    company_id: str | None = Field(None, max_length=36)
    phone: str | None = Field(None, max_length=40)
    principal_centavos: int = Field(ge=100, le=10**11)
    monthly_rate_bp: int = Field(ge=0, le=2_000)
    term_months: int = Field(ge=1, le=360)
    method: Literal["flat", "diminishing"] = "diminishing"


@loans.post("", status_code=201)
def apply_loan(me: CurrentUser, access: may("loans.edit"), db: DB, settings: SettingsDep, body: LoanIn) -> dict:
    n = Loan(number=work.next_number(db, Loan, "LN", today(settings)), created_by=me.full_name, schedule=[], payments=[], **body.model_dump())
    db.add(n)
    db.flush()
    audit(db, me, "loan.applied", target=f"{n.number} · {n.borrower}", target_type="loan", target_id=n.id)
    db.commit()
    return loan_out(n)


@loans.get("/{loan_id}")
def read_loan(_: may("loans.view"), db: DB, loan_id: str) -> dict:
    return loan_out(found(db, Loan, loan_id, "loan"))


class ReleaseIn(Api):
    on: date | None = None
    method: Literal["cash", "bank", "ewallet"] = "cash"


@loans.post("/{loan_id}/release")
def release_loan(me: CurrentUser, access: may("loans.release"), db: DB, settings: SettingsDep, loan_id: str, body: ReleaseIn) -> dict:
    n = found(db, Loan, loan_id, "loan")
    kinds.release(db, n, on=body.on or today(settings), method=body.method, slug=getattr(settings, "company", None))
    audit(db, me, "loan.released", target=n.number, target_type="loan", target_id=n.id)
    db.commit()
    return loan_out(n)


@loans.post("/{loan_id}/cancel")
def cancel_loan(me: CurrentUser, access: may("loans.edit"), db: DB, loan_id: str) -> dict:
    n = found(db, Loan, loan_id, "loan")
    if n.status != "applied":
        raise work.conflict("Only a loan not yet released can be cancelled.")
    n.status = "cancelled"
    audit(db, me, "loan.cancelled", target=n.number, target_type="loan", target_id=n.id)
    db.commit()
    return loan_out(n)


@loans.post("/{loan_id}/payments")
def collect(me: CurrentUser, access: may("loans.collect"), db: DB, settings: SettingsDep, loan_id: str, body: PayIn) -> dict:
    n = found(db, Loan, loan_id, "loan")
    p = kinds.pay_loan(db, n, on=body.on or today(settings), method=body.method, amount=body.amount_centavos, reference=body.reference,
                       by=me.full_name, slug=getattr(settings, "company", None))
    audit(db, me, "loan.paid", target=f"{n.number} · {p['amountCentavos'] / 100:,.2f}", target_type="loan", target_id=n.id)
    db.commit()
    return loan_out(n)


for part in (hotel, school, projects, loans):
    router.include_router(part)
