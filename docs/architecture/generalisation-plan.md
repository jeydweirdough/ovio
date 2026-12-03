# Making Ovio fit any business (generalisation plan)

Written 2026-12-04. **Decision (owner):** Ovio is sold to **any small or medium business in the
Philippines** first, and later to **corporates with several businesses** (groups of companies).
Today it reads as a pharma distributor's system (it was built for Getmeds). This plan sorts what we
have into layers, lists what is in the way, and orders the work.

## 1. The layers

| Layer | Who gets it | Who changes it |
|---|---|---|
| **Core** | Every company | Us (code) |
| **Industry pack** (Pharma first; Retail, Services later) | A company that switches it on | Us (code); the company switches it on |
| **Country** (Philippines: BIR, TIN, VAT, pesos, Manila time) | Every company (our market is the Philippines) | Us (code) |
| **Company settings** (its own words, fields, approval rules, numbering, letterhead) | Each company | The company's administrator, no developer |
| **One client's own** (Getmeds, 2MG, GPI) | Nobody in the product | Moves out: to settings, data or a one-off tool |

The Philippines layer is not a problem to solve now: our market is the Philippines, so BIR forms,
TIN and VAT stay where they are. They only need separating if we sell abroad.

## 2. What we have, sorted

✅ already general · 🟡 general but worded or wired for pharma · 💊 pharma pack · 🇵🇭 Philippines · ⛔ one client's own

### Platform (Admin Console)

| Feature | Today | Work |
|---|---|---|
| Accounts, one sign-in, two-step, sessions | ✅ | — |
| Roles and permissions, reach (own / team / everyone below) | ✅ | — |
| Role presets **Mentor / Coach / Coachee** | 🟡 | General presets (Manager / Team lead / Staff); Mentor/Coach/Coachee become the Pharma preset |
| Org chart, unit heads, reports-to, watchers | ✅ | — |
| Approval slips up the chain | ✅ but fixed: at most 2 managers, then a group | Company approval rules (by amount, document, department) — Phase C |
| HR records, activity per person, audit log, recycle bin | ✅ | — |
| Company profile, letterhead, logo | ✅ | — |
| Feature switches per company | ❌ removed 2026-11-17 | Bring back, simpler: one switch per pack/feature — Phase A |

### CRM

| Feature | Today | Work |
|---|---|---|
| Customers, contacts, deals, quotes, follow-ups, sales orders | ✅ | — |
| Customer types, form sections and **custom fields** | ✅ (CRM only) | Same idea for other apps — Phase C |
| Company's own words (**Settings → Terms**: Account/Doctor, Product presentation/Detailing, Location/Clinic, Product family/Molecule) | ✅ the right pattern, CRM only, 5 words | Make it system-wide — Phase A |
| Field sales: plans, visits, photos, offline, routes | 🟡 (made for doctor visits; fits any route sales or service visits) | Wording through Terms; switch "Field sales" |
| Price types, issuers, team and special prices, promos, bundles | 🟡 distribution-shaped | Keep; make optional for simple sellers (one price list) |
| Rx check on quotes and orders | 💊 | Behind the Pharma switch |
| Patient assistance (DSWD-AICS, PCSO-IMAP…) | 💊 | Behind the Pharma switch |
| KPIs, scorecards, targets | ✅ (measure names already follow Terms) | — |
| Trade profile using a "2MG sales, last 12 months" field | ⛔ | Generalise to "sales through a related company" or remove |
| Discord store "the Getmeds format" numbering | ⛔ | Company numbering setting |
| Defaults `getmeds` / `northwind` as local companies | ⛔ (dev only) | Neutral demo company names |

### Inventory

| Feature | Today | Work |
|---|---|---|
| Items, warehouses, locations, stock, movements | ✅ | — |
| Batches, expiry and serial numbers, FEFO, quality checks | ✅ (food, cosmetics, chemicals, electronics too); already switched on per item (`track_batches`, `track_expiry`, `track_serials`, off by default) | — |
| Packs that can be broken, units | ✅ | — |
| Purchase orders, receipts, replenishment, consignment, vendors | ✅ | — |
| Deliveries, couriers, packages, scanning, counts, transfers | ✅ | — |
| Item registrations (CPR file, FDA inspection) | 💊 / 🟡 | Rename "Product registrations / permits"; CPR and FDA become the Pharma preset |
| Services (things sold without stock) | ❌ | Item kind "service" (no stock) — Phase D |

### Finance (Books)

| Feature | Today | Work |
|---|---|---|
| Chart of accounts, journal, invoices, payments, bills, vouchers, banks, budgets, fixed assets, closing | ✅ | — |
| BIR forms (2307, 2550Q, 1702Q, DAT), TIN, VAT, withholding | 🇵🇭 | Keep (our market) |
| **One company's books per database** | ✅ for one company, ⛔ for groups | Several companies' books + consolidation — Phase E (corporate) |
| Company review "2mg / gpi", petty cash "2MG's", lists filtered to '2mg' | ⛔ | Remove from the product: 2MG's reconciliation becomes data, not code |
| Zoho Books importers, Oojeema imports | ⛔/🟡 one-off migrations | Move to tools; a general "import from CSV" for opening balances, customers, items, suppliers |

### Pharmacy

| Feature | Today | Work |
|---|---|---|
| Prescriptions, dispensing, pharmacist checks, medicines, patients | 💊 | The Pharma pack's own app |
| Counter sales | 🟡 | Useful to any shop: a general **counter sale / simple POS** in the Retail pack — Phase D |

### The one app (screens)

| What | Today | Work |
|---|---|---|
| Labels written into the screens ("Doctors", "Rx", "Pharmacy") | 🟡 | Read from Terms — Phase A/B |
| Menu by work | ✅ | Hide what a company switched off — Phase A |
| Brand | "B" logo still | New Ovio logo (owner) |
| Seed tools (BEA price list, Getmeds set-up), sample accounts at Getmeds | ⛔ (tools) | Keep as tools; add a neutral demo company |

## 3. What is missing for "any business"

1. **Start-up per company:** a set-up that asks the kind of business (Distribution, Retail shop, Services,
   Pharma distribution, Pharmacy…) and switches the right features on, with the right words, roles and
   number series. Today a new company gets everything, worded for pharma.
2. **Feature switches:** off = gone from menus, home, searches and refused by the API.
3. **The company's own words everywhere** (Terms beyond the CRM's five).
4. **Custom fields beyond the CRM:** items, vendors, sales orders, invoices, bills.
5. **Approval rules the company sets:** "purchase orders over ₱50,000 need the department head and Finance".
6. **Numbering per document type** set by the company (Finance has number series; Inventory/CRM prefixes are fixed).
7. **Services and simple retail:** service items (no stock), a counter sale for shops.
8. **Import from spreadsheets** to move in: customers, items, suppliers, opening stock and balances.

For **corporates (later)**: one Finance per company in a group with consolidation, inter-company
sales and transfers, group-wide reports, and branches with their own numbering.

## 4. Order of work

| Phase | What | Size | Why first |
|---|---|---|---|
| **A. Clean product** | Take Getmeds/2MG/GPI-only code out of the product (2MG review in Finance, 2MG field, Getmeds defaults); feature switches; system-wide Terms; general role presets | M (2–3 weeks) | Nothing else makes sense while the product is one client's |
| **B. Pharma pack** | Rx checks, patient assistance, CPR/FDA, doctor wording, the Pharmacy app all behind the Pharma switch, on for Getmeds | M (2 weeks) | Getmeds keeps everything; others never see it |
| **C. Company settings** | Custom fields in Inventory/Finance, approval rules, numbering per document | L (4–6 weeks) | What SMB buyers ask for in demos |
| **D. More kinds of business** | Service items, counter sale / simple POS, CSV imports, the set-up by kind of business | L (4–6 weeks) | Opens shops and service companies |
| **E. Corporate** | Group of companies in Finance, consolidation, inter-company, group reports | XL (2–3 months) | Later, as decided |

Sizes are rough, for one developer with this assistant, and include tests.

## 5. Decisions for the owner (asked 2026-12-04; answers in section 6)

1. **Kinds of business for the set-up** (first list): General, Distribution/wholesale, Retail shop, Services, Pharma distribution, Pharmacy — anything to add or drop?
2. **2MG's reviewed books in Finance:** may that code go, with 2MG's verified data kept as ordinary records?
3. **Default role presets:** Owner / Manager / Team lead / Staff / Accountant / Warehouse? (Mentor/Coach/Coachee stays as Getmeds' and the Pharma preset.)
4. **Retail and services:** which first after Pharma — a counter sale (POS) or service items?
5. **Pricing/packaging of Ovio itself** (per user, per app, per pack) — affects how switches are grouped.

## 6. Owner's answers (2026-12-04) and the business presets

- **Default = General.** A company that picks no kind of business gets General.
- **2MG's review code in Finance** goes (one client's clean-up); their records stay as ordinary data.
- **Default roles are corporate roles**, and every one can be renamed, changed, removed or added by the company.
- **Built for general**: the core serves everyone; presets only switch features on and set words, roles, fields and numbering.
- **Pricing of Ovio**: not decided yet.

### The 10 most common kinds of business in the Philippines

From the PSA List of Establishments (via DTI). 2023: 1,246,373 establishments, 99.6% of them MSMEs.

| Rank | PSIC sector | Share of MSMEs | Count |
|---|---|---|---|
| 1 | Wholesale and retail trade; repair of motor vehicles | 48.7% (2023) | 604,313 (2023) |
| 2 | Accommodation and food service | 15.3% (2023) | 190,899 (2023) |
| 3 | Manufacturing | 11.3% (2023) | 133,504 (2022) |
| 4 | Other service activities (salons, laundries, repair of goods) | 7.0% (2023) | 71,145 (2022) |
| 5 | Financial and insurance (lending, pawnshops) | 4.3% (2023) | 50,782 (2022) |
| 6 | Human health and social work | 2.9% (2020) | |
| 7 | Education | 1.8% (2020) | |
| 8 | Administrative and support (BPO, manpower, security, travel agencies) | 1.7% (2020) | |
| 9 | Professional, scientific and technical (accounting, law, engineering, advertising) | 1.6% (2020) | |
| 10 | Others: construction, transport and storage, real estate, ICT | rest | |

Sector 1 is split in two (a shop and a distributor need very different things), and 6–10 grouped
where the software is the same, which gives these presets:

| # | Preset | Who | What it switches on (beyond General) | Ready today? |
|---|---|---|---|---|
| 0 | **General** (default) | Anyone | Customers and sales (quotes, orders, invoices), items and stock, purchasing, the books, employees and roles, approvals, reports | ✅ mostly (needs Phase A clean-up) |
| 1 | **Retail store** | Sari-sari, grocery, convenience, hardware, boutique, pharmacy store | Counter sale / POS, cash drawer and Z-reading, barcode scanning, simple price list, stock reorder | 🟡 needs a general POS (Pharmacy's counter sale is the start) |
| 2 | **Wholesale and distribution** | Distributors, dealers, importers (pharma distribution as an add-on) | Price lists and customer types, sales team and field sales, deliveries and couriers, credit limits, batches/expiry | ✅ this is what Ovio is today |
| 3 | **Food and beverage** | Restaurants, cafés, carinderias, catering, kiosks | POS with tables/orders, recipes (ingredients used per dish), kitchen orders | ❌ needs POS + recipes |
| 4 | **Hotel and accommodation** | Hotels, resorts, inns | Rooms, bookings, check-in/out, folios | ❌ new module |
| 5 | **Manufacturing** | Food processing, garments, furniture, fabrication | Bills of materials, production orders, raw materials vs finished goods, costing | ❌ new module (Inventory is the base) |
| 6 | **Personal and repair services** | Salons, spas, laundries, auto and motor repair, appliance repair | Job orders / appointments, service items (no stock), parts used, technician | 🟡 needs service items + job orders |
| 7 | **Lending and financing** | Lending companies, pawnshops, cooperatives | Loans, amortisation schedules, collections, penalties | ❌ new module |
| 8 | **Health clinics** | Medical/dental clinics, diagnostic labs (pharmacy store = Retail + Pharmacy add-on) | Patients, appointments, services billed, prescriptions | 🟡 Pharmacy app has patients/prescriptions |
| 9 | **Schools and training** | Schools, review and training centers | Students, enrollment, tuition and fees, statements of account | ❌ new module |
| 10 | **Professional services and agencies** | Accounting/law/engineering firms, BPO, manpower and security agencies, consultants | Clients, projects, timesheets, billing by hours or retainer, contracts | 🟡 needs service items + projects/timesheets |

Add-on packs on top of any preset: **Pharma** (Rx checks, CPR/FDA, doctor visits, patient assistance, the Pharmacy app).

### Default corporate roles (every company can rename, change, remove or add)

| Role | Reach | Typical permissions |
|---|---|---|
| **Owner / President** | Everything | Everything, including company settings and employees |
| **General Manager** | Everything | All records and approvals; not company settings |
| **Department Head** | Their department and below | Approve, assign, reports, records of their department |
| **Supervisor** | Their team | Approve within limits, assign, team records |
| **Staff** | Own records | Create and update their own work, submit for approval |
| **Accountant / Finance Officer** | Everything in Finance | Journal, invoices, payments, bills, BIR forms, closing |
| **Cashier** | Own register | Counter sales, receive payments, cash drawer |
| **Sales Officer** | Own customers | Customers, quotes, sales orders |
| **Purchasing Officer** | Purchasing | Vendors, purchase orders, receipts |
| **Inventory / Warehouse Officer** | Warehouses | Receiving, deliveries, counts, transfers |
| **HR Officer** | Employees | Employees and HR records (no money) |
| **Auditor** | Everything, read-only | Read and export, never change |
| **System Administrator** | Ovio set-up | Employees, roles, apps, integrations; no business records |

Presets add their own (e.g. Retail: Store Manager, Cashier; Clinic: Doctor, Nurse, Front desk;
Pharma: Mentor/Coach/Coachee).
