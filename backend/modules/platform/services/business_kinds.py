"""Kinds of business and the features a company switches on (2026-12-04, owner: built for general use,
with presets for the most common kinds of business in the Philippines; none picked = General).

A kind of business is only a starting point: picking one at set-up switches its features on, sets the words
the company's screens use and suggests extra roles. Every switch and word stays the company's to change.
docs/architecture/generalisation-plan.md section 6 has the list and where it comes from (PSA List of
Establishments).

FEATURES are what a company can switch on or off. Off means: gone from menus and home, and refused by the
apps' APIs. Everything not listed here is core: every company has it.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Feature:
    key: str
    name: str
    about: str
    app: str  # the app it lives in ("crm", "inventory", "finance", "pharmacy")
    pack: str | None = None  # an add-on pack it belongs to ("pharma")


FEATURES: tuple[Feature, ...] = (
    Feature("field_sales", "Field sales", "Visit plans, visits with photos (offline too), routes and field scorecards.", "crm"),
    Feature("price_lists", "Price lists and customer types", "Several prices per item by customer type, team prices, issuers and promos.", "crm"),
    Feature("shipping", "Deliveries by courier", "Couriers, tracking numbers, shipping fees and proof of delivery.", "inventory"),
    Feature("consignment", "Consignment", "Stock a vendor leaves with you, paid for as it sells.", "inventory"),
    Feature("quality_checks", "Quality checks on arrival", "Received goods held until checked.", "inventory"),
    Feature("replenishment", "Automatic reordering", "Draft purchase orders when stock runs low.", "inventory"),
    # The Pharma pack.
    Feature("rx_checks", "Prescription (Rx) checks", "Quotes and orders for prescription items checked by a pharmacist.", "crm", "pharma"),
    Feature("patient_assistance", "Patient assistance", "Requests for government and foundation assistance (DSWD-AICS, PCSO-IMAP…).", "crm", "pharma"),
    Feature("product_registrations", "Product registrations (CPR/FDA)", "Each item's registration, its file and inspections.", "inventory", "pharma"),
)
FEATURE = {f.key: f for f in FEATURES}

# The words of the pharma pack (the CRM's Terms; the general words are the CRM's own).
PHARMA_TERMS = {"visited": {"one": "Doctor", "many": "Doctors"}, "visited_type": "doctor", "detailing": "Detailing",
                "site": "Clinic", "generic_name": "Molecule"}


@dataclass(frozen=True)
class Kind:
    key: str
    name: str
    who: str  # examples, in the people's own words
    features: tuple[str, ...] = ()
    ready: str = "ready"  # "ready", "partly" (some of what it needs is still to be built) or "planned"
    needs: str = ""  # what is still to be built for it, in plain words
    roles: tuple[str, ...] = ()  # extra role names suggested at set-up, besides the corporate ones
    terms: dict = field(default_factory=dict)


KINDS: tuple[Kind, ...] = (
    Kind("general", "General", "Any business: the default when none is picked."),
    Kind("distribution", "Wholesale and distribution", "Distributors, dealers, importers",
         ("field_sales", "price_lists", "shipping", "consignment", "quality_checks", "replenishment"),
         roles=("Sales Manager", "Delivery Coordinator")),
    Kind("pharma_distribution", "Pharmaceutical distribution", "Pharma and medical supply distributors",
         ("field_sales", "price_lists", "shipping", "consignment", "quality_checks", "replenishment",
          "rx_checks", "patient_assistance", "product_registrations"),
         roles=("Mentor", "Coach", "Coachee", "Pharmacist"), terms=PHARMA_TERMS),
    Kind("retail", "Retail store", "Sari-sari stores, groceries, convenience, hardware, boutiques, pharmacies",
         ("replenishment",), "partly", "A counter sale (POS) with a cash drawer", ("Store Manager", "Cashier")),
    Kind("food", "Food and beverage", "Restaurants, cafés, carinderias, catering, food kiosks",
         ("replenishment",), "planned", "A POS with tables and kitchen orders, and recipes", ("Restaurant Manager", "Cashier", "Cook")),
    Kind("hotel", "Hotel and accommodation", "Hotels, resorts, inns", (), "planned", "Rooms, bookings, check-in and check-out",
         ("Front Desk", "Housekeeping")),
    Kind("manufacturing", "Manufacturing", "Food processing, garments, furniture, fabrication",
         ("quality_checks", "replenishment"), "planned", "Bills of materials and production orders", ("Production Supervisor", "QA Officer")),
    Kind("repair_services", "Personal and repair services", "Salons, spas, laundries, auto and motor repair, appliance repair",
         (), "partly", "Job orders and appointments, and services sold without stock", ("Service Advisor", "Technician")),
    Kind("lending", "Lending and financing", "Lending companies, pawnshops, cooperatives", (), "planned",
         "Loans, amortisation schedules and collections", ("Loan Officer", "Collector")),
    Kind("clinic", "Health clinic", "Medical and dental clinics, diagnostic labs", (), "partly",
         "Appointments and services billed to patients", ("Doctor", "Nurse", "Front Desk")),
    Kind("school", "School and training", "Schools, review and training centers", (), "planned",
         "Students, enrollment, tuition and statements of account", ("Registrar", "Teacher")),
    Kind("professional", "Professional services and agencies", "Accounting, law and engineering firms, BPO, manpower and security agencies",
         (), "partly", "Projects, timesheets and billing by the hour or retainer", ("Partner", "Associate")),
)
KIND = {k.key: k for k in KINDS}
DEFAULT = "general"


def kind_of(key: str | None) -> Kind:
    return KIND.get(key or DEFAULT, KIND[DEFAULT])


def features_of(kind_key: str | None, saved: dict[str, bool] | None = None) -> dict[str, bool]:
    """Every feature, on or off: the kind's starting point, then what the company switched itself."""
    start = set(kind_of(kind_key).features)
    out = {f.key: f.key in start for f in FEATURES}
    for key, on in (saved or {}).items():
        if key in out:
            out[key] = bool(on)
    return out


def kinds_out() -> list[dict]:
    return [{"key": k.key, "name": k.name, "who": k.who, "ready": k.ready, "needs": k.needs, "features": list(k.features),
             "roles": list(k.roles)} for k in KINDS]


def features_out() -> list[dict]:
    return [{"key": f.key, "name": f.name, "about": f.about, "app": f.app, "pack": f.pack} for f in FEATURES]
