"""The service kinds (2026-12-04): hotel stays, enrollment and fees, project time and bills, and loans."""
from datetime import date, timedelta

from sqlalchemy import select


def test_a_room_is_never_booked_twice_and_checks_out_paid(client, ana):
    room = client.post("/hotel/rooms", json={"name": "101", "roomType": "Deluxe", "rateCentavos": 250_000}, headers=ana).json()
    today = date.today()
    stay = {"customerName": "Ana Santos", "roomId": room["id"], "arrivesOn": today.isoformat(), "leavesOn": (today + timedelta(days=2)).isoformat(),
            "extras": [{"description": "Breakfast", "quantity": 2, "unitPriceCentavos": 30_000}]}
    s = client.post("/hotel/stays", json=stay, headers=ana)
    assert s.status_code == 201, s.text
    s = s.json()
    assert s["nights"] == 2 and s["totalCentavos"] == 2 * 250_000 + 60_000
    clash = {**stay, "customerName": "Ben", "arrivesOn": (today + timedelta(days=1)).isoformat(), "leavesOn": (today + timedelta(days=3)).isoformat()}
    assert client.post("/hotel/stays", json=clash, headers=ana).status_code == 409
    after = {**stay, "customerName": "Ben", "arrivesOn": (today + timedelta(days=2)).isoformat(), "leavesOn": (today + timedelta(days=3)).isoformat()}
    assert client.post("/hotel/stays", json=after, headers=ana).status_code == 201  # leaves the day the next arrives
    assert client.post(f"/hotel/stays/{s['id']}/move", json={"to": "checked_in"}, headers=ana).status_code == 200
    assert client.post(f"/hotel/stays/{s['id']}/move", json={"to": "checked_out"}, headers=ana).status_code == 409  # unpaid
    assert client.post(f"/hotel/stays/{s['id']}/payments", json={"amountCentavos": 560_000, "method": "card"}, headers=ana).status_code == 200
    assert client.post(f"/hotel/stays/{s['id']}/move", json={"to": "checked_out"}, headers=ana).json()["status"] == "checked_out"
    desk = client.get("/hotel", headers=ana).json()
    assert desk["rooms"][0]["stay"] is None or desk["rooms"][0]["stay"]["customerName"] == "Ben"


def test_enrollment_fees_and_the_statement(client, ana):
    st = client.post("/school/students", json={"name": "Juan dela Cruz", "level": "Grade 7", "guardian": "Maria dela Cruz"}, headers=ana).json()
    body = {"studentId": st["id"], "term": "SY 2026-2027", "program": "Grade 7",
            "fees": [{"description": "Tuition", "quantity": 1, "unitPriceCentavos": 4_000_000}, {"description": "Miscellaneous", "quantity": 1, "unitPriceCentavos": 500_000}]}
    e = client.post("/school/enrollments", json=body, headers=ana).json()
    assert e["totalCentavos"] == 4_500_000 and e["customerName"] == "Maria dela Cruz"
    assert client.post("/school/enrollments", json=body, headers=ana).status_code == 409  # once per term and program
    client.post(f"/school/enrollments/{e['id']}/payments", json={"amountCentavos": 1_500_000}, headers=ana)
    owing = client.get("/school/enrollments", params={"owing": True}, headers=ana).json()["items"]
    assert owing[0]["balanceCentavos"] == 3_000_000
    assert client.get("/school/students", headers=ana).json()["items"][0]["balanceCentavos"] == 3_000_000


def test_hours_are_billed_once_and_a_fixed_fee_in_parts(client, ana):
    p = client.post("/projects", json={"clientName": "ACME Corp", "name": "Annual audit", "billing": "hourly", "rateCentavos": 200_000}, headers=ana).json()
    today = date.today().isoformat()
    client.post(f"/projects/{p['id']}/time", json={"workedOn": today, "minutes": 90, "note": "Fieldwork"}, headers=ana)
    client.post(f"/projects/{p['id']}/time", json={"workedOn": today, "minutes": 30}, headers=ana)
    bill = client.post(f"/projects/{p['id']}/bills", json={}, headers=ana).json()
    assert bill["totalCentavos"] == 2 * 200_000 and bill["number"].startswith("BL-")
    assert client.post(f"/projects/{p['id']}/bills", json={}, headers=ana).status_code == 409  # nothing unbilled
    fixed = client.post("/projects", json={"clientName": "ACME Corp", "name": "Website", "billing": "fixed", "rateCentavos": 1_000_000}, headers=ana).json()
    assert client.post(f"/projects/{fixed['id']}/bills", json={"amountCentavos": 400_000}, headers=ana).json()["totalCentavos"] == 400_000
    assert client.post(f"/projects/{fixed['id']}/bills", json={"amountCentavos": 700_000}, headers=ana).status_code == 409
    paid = client.post(f"/projects/bills/{bill['id']}/payments", json={"amountCentavos": 400_000, "method": "bank"}, headers=ana).json()
    assert paid["balanceCentavos"] == 0


def test_a_loan_schedule_interest_first_and_closing(app, client, ana):
    loan = client.post("/loans", json={"borrower": "Pedro Penduko", "principalCentavos": 1_000_000, "monthlyRateBp": 300, "termMonths": 3, "method": "flat"}, headers=ana).json()
    assert loan["status"] == "applied" and len(loan["preview"]) == 3
    assert client.post(f"/loans/{loan['id']}/payments", json={"amountCentavos": 1000}, headers=ana).status_code == 409  # not released
    loan = client.post(f"/loans/{loan['id']}/release", json={"method": "cash"}, headers=ana).json()
    assert [r["interestCentavos"] for r in loan["schedule"]] == [30_000] * 3 and sum(r["principalCentavos"] for r in loan["schedule"]) == 1_000_000
    first = client.post(f"/loans/{loan['id']}/payments", json={"amountCentavos": 100_000}, headers=ana).json()
    assert first["payments"][0]["interestCentavos"] == 30_000 and first["payments"][0]["principalCentavos"] == 70_000
    rest = client.post(f"/loans/{loan['id']}/payments", json={"amountCentavos": first["owedCentavos"]}, headers=ana).json()
    assert rest["status"] == "closed" and rest["owedCentavos"] == 0
    dim = client.post("/loans", json={"borrower": "Maria", "principalCentavos": 1_200_000, "monthlyRateBp": 200, "termMonths": 12}, headers=ana).json()
    dim = client.post(f"/loans/{dim['id']}/release", json={}, headers=ana).json()
    assert sum(r["principalCentavos"] for r in dim["schedule"]) == 1_200_000 and dim["schedule"][0]["interestCentavos"] == 24_000
    from modules.crm.links.business_events import OutboxEvent
    with app.state.sessions() as db:
        kinds = [e.kind for e in db.scalars(select(OutboxEvent).where(OutboxEvent.kind.like("loan.%")))]
    assert kinds.count("loan.released") == 2 and kinds.count("loan.paid") == 2
