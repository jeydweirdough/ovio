"""Sample accounts for trying Ovio (2026-12-04): one employee per kind of work, so each part of the
system (and every transaction in it) can be seen as the person who does it.

    uv run python -m modules.platform.tools.demo_accounts            # make them (this computer only)
    GET /public/demo-accounts                                        # the sign-in page's list

Never in production: Settings.demo_accounts_on is false there whatever DEMO_ACCOUNTS says, the list
answers 404 and the tool refuses. They share one password, shown on the sign-in page on purpose, so
they must never exist on a server. Each takes an existing role of the company by its name; a role the
company doesn't have is left out (and said so by the tool).
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.security import hash_password
from modules.platform.auth import passwords
from modules.platform.auth.access_roles import modules_of
from modules.platform.auth.accounts import account_by_email
from modules.platform.data.models import AccessRole, AccessRolePermission, Account, Company, Identity, IdentityApp, User

DOMAIN = "demo.ovio.test"
PASSWORD = "Ovio-Demo-2026"
COMPANY = "getmeds"


@dataclass(frozen=True)
class Sample:
    key: str          # the email's name part: <key>@demo.ovio.test
    name: str
    role: str         # the company's role, by name ("" = none: the company administrator has everything)
    group: str        # where it sits on the sign-in page's list
    does: str         # what to try as them, in plain words
    admin: bool = False
    operator: bool = False


SAMPLES = [
    Sample("admin", "Ana Administrator", "Administrator", "Running the company",
           "Everything: employees, roles and the org chart, company settings, and every app's records, approvals and reports.", admin=True),
    Sample("auditor", "Audrey Auditor", "Auditor", "Running the company",
           "Reads Finance and Inventory: ledgers, invoices, stock and their reports, without changing anything."),
    Sample("mentor", "Marco Mentor", "Manager", "Selling (CRM)",
           "Heads a sales division: the team's customers, deals and quotes, approvals, targets and KPIs."),
    Sample("coach", "Carla Coach", "Team Lead", "Selling (CRM)",
           "Leads a team: approves quotes and orders, reviews field plans and visits, the team's pipeline."),
    Sample("district", "Dino District Coach", "District coach", "Selling (CRM)",
           "Coaches field agents in a district: their plans, visits and scorecards."),
    Sample("coachee", "Cora Coachee", "Salesperson", "Selling (CRM)",
           "Sells: customers, deals, quotes and sales orders of their own, follow-ups and reports."),
    Sample("field", "Felix Field Agent", "Field agent", "Selling (CRM)",
           "Visits doctors: the day's plan, logging visits with photos (works offline), adding doctors."),
    Sample("finance-crm", "Fiona Finance (prices)", "Finance", "Selling (CRM)",
           "Finance's side of selling: price approvals, special prices and customers' credit."),
    Sample("sales", "Sam Sales Desk", "Sales", "Stock and orders (Inventory)",
           "The sales desk: sales orders, deliveries and their status, from order to invoice."),
    Sample("warehouse", "Wendy Warehouse", "Warehouse", "Stock and orders (Inventory)",
           "The warehouse: receiving, picking and packing, deliveries, counts, transfers and quality checks."),
    Sample("purchasing", "Paolo Purchasing", "Purchasing", "Stock and orders (Inventory)",
           "Buying: vendors, purchase orders, replenishment, consignment and receipts."),
    Sample("accounting", "Aida Accounting", "Finance Staff", "The books (Finance)",
           "The books: invoices and payments, bills and vouchers, journal entries, banks, BIR forms and reports."),
    Sample("pharmacist", "Paula Pharmacist", "Pharmacist", "Pharmacy",
           "The pharmacist: prescriptions and Rx checks, dispensing, counter sales and medicines."),
    Sample("pharmacy-assistant", "Pia Pharmacy Assistant", "Pharmacy Assistant", "Pharmacy",
           "Helps at the counter: counter sales, patients and stock, without the pharmacist's checks."),
    Sample("operator", "Oscar Ovio Operator", "", "Running Ovio itself",
           "An Ovio operator: every company, services and connections, events between apps (Operations).", operator=True),
]


def email_of(s: Sample) -> str:
    return f"{s.key}@{DOMAIN}"


def listed(db: Session) -> list[dict]:
    """The samples that exist here and can sign in, in the page's order, each with its password."""
    out = []
    for s in SAMPLES:
        account = account_by_email(db, email_of(s))
        if account is None or account.status != "active":
            continue
        out.append({"email": email_of(s), "password": PASSWORD, "name": s.name, "role": s.role or "Ovio operator",
                    "group": s.group, "does": s.does})
    return out


def seed(db: Session, company_slug: str = COMPANY) -> list[str]:
    """Make (or put right) every sample at the company: its role, the apps its role works in, the shared
    password, nothing to change at first sign-in. Says what it did, line by line. Doesn't commit."""
    company = db.scalar(select(Company).where(Company.slug == company_slug))
    if company is None:
        raise SystemExit(f"There's no company {company_slug!r} here.")
    roles = {r.name.lower(): r for r in db.scalars(select(AccessRole).where(AccessRole.company_id == company.id))}
    apps = modules_of(db, company.id)
    hashed, now, said = hash_password(PASSWORD), datetime.now(UTC), []

    for s in SAMPLES:
        email = email_of(s)
        if s.operator:
            account = account_by_email(db, email)
            if account is None:
                account = Account(email=email, full_name=s.name, password_hash=hashed, password_changed_at=now, is_operator=True)
                db.add(account)
                db.flush()
                if db.scalar(select(User.id).where(func.lower(User.email) == email)) is None:
                    db.add(User(email=email, full_name=s.name, password_hash=hashed, password_changed_at=now, role="admin"))
                said.append(f"+ {email}  operator")
            account.is_operator, account.status, account.must_change_password = True, "active", False
            passwords.set_for(db, email, hashed, now)
            continue

        role = roles.get(s.role.lower()) if s.role else None
        if s.role and role is None:
            said.append(f"- {email}  skipped: {company.name} has no role {s.role!r}")
            continue
        person = db.scalar(select(Identity).where(Identity.company_id == company.id, func.lower(Identity.email) == email))
        if person is None:
            person = Identity(company_id=company.id, full_name=s.name, email=email, title=f"Sample: {s.role or 'Administrator'}")
            db.add(person)
            said.append(f"+ {email}  {s.role or 'company administrator'}")
        person.full_name, person.status, person.deleted_at = s.name, "active", None
        person.access_role_id = role.id if role else None
        person.is_company_admin = s.admin
        db.flush()

        # The apps the role works in (an administrator: every app the company has).
        if s.admin or (role is not None and role.is_admin):
            wanted = {a.id for a in apps}
        else:
            keys = set(db.scalars(select(AccessRolePermission.app_key).where(AccessRolePermission.role_id == role.id)))
            wanted = {a.id for a in apps if a.key in keys}
        for app_id in wanted:
            if db.get(IdentityApp, (person.id, app_id)) is None:
                db.add(IdentityApp(identity_id=person.id, application_id=app_id, granted_by="sample accounts"))
        db.flush()

        passwords.set_for(db, email, hashed, now)
        account = account_by_email(db, email)
        if account is not None:
            account.status, account.must_change_password = "active", False
    return said
