"""Service work (2026-12-04): appointments with no double booking, and job orders that are worked, paid in full
(each payment told to Finance) and only then released."""
from sqlalchemy import select


def test_appointments_do_not_double_book(client, ana):
    me = client.get("/auth/me", headers=ana).json()["user"]
    slot = {"customerName": "Juan Cruz", "service": "Haircut", "withId": me["id"], "startsAt": "2026-12-10T10:00:00+08:00", "minutes": 30}
    first = client.post("/appointments", json=slot, headers=ana)
    assert first.status_code == 201, first.text
    assert first.json()["number"].startswith("AP-202612-")
    clash = client.post("/appointments", json={**slot, "customerName": "Maria", "startsAt": "2026-12-10T10:15:00+08:00"}, headers=ana)
    assert clash.status_code == 409
    assert client.post("/appointments", json={**slot, "customerName": "Maria", "startsAt": "2026-12-10T10:30:00+08:00"}, headers=ana).status_code == 201
    a = first.json()
    assert client.post(f"/appointments/{a['id']}/status", json={"status": "done"}, headers=ana).status_code == 409  # not arrived yet
    assert client.post(f"/appointments/{a['id']}/status", json={"status": "arrived"}, headers=ana).json()["status"] == "arrived"
    week = client.get("/appointments", params={"on": "2026-12-10", "days": 1}, headers=ana).json()
    assert len(week["items"]) == 2


def test_a_job_order_is_paid_before_release(app, client, ana):
    body = {"customerName": "Pedro Reyes", "subject": "Honda Click 125, plate 123ABC", "problem": "Change oil, brakes squeak",
            "lines": [{"description": "Change oil", "kind": "labour", "quantity": 1, "unitPriceCentavos": 30000},
                      {"description": "Engine oil 1L", "kind": "part", "quantity": 2, "unitPriceCentavos": 35000}]}
    j = client.post("/job-orders", json=body, headers=ana).json()
    assert j["number"].startswith("JO-") and j["totalCentavos"] == 100_000 and j["status"] == "received"
    assert client.post(f"/job-orders/{j['id']}/move", json={"to": "ready"}, headers=ana).status_code == 409  # work it first
    for to in ("in_progress", "ready"):
        assert client.post(f"/job-orders/{j['id']}/move", json={"to": to}, headers=ana).status_code == 200
    assert client.post(f"/job-orders/{j['id']}/move", json={"to": "released"}, headers=ana).status_code == 409  # unpaid
    assert client.post(f"/job-orders/{j['id']}/payments", json={"amountCentavos": 200_000}, headers=ana).status_code == 409  # more than owed
    paid = client.post(f"/job-orders/{j['id']}/payments", json={"amountCentavos": 60_000, "method": "cash"}, headers=ana).json()
    paid = client.post(f"/job-orders/{j['id']}/payments", json={"amountCentavos": 40_000, "method": "ewallet", "reference": "GC-1"}, headers=ana).json()
    assert paid["balanceCentavos"] == 0 and len(paid["payments"]) == 2
    assert client.post(f"/job-orders/{j['id']}/move", json={"to": "released"}, headers=ana).json()["status"] == "released"
    from modules.crm.links.business_events import OutboxEvent
    with app.state.sessions() as db:
        sent = [e.data for e in db.scalars(select(OutboxEvent).where(OutboxEvent.kind == "service.paid"))]
    assert sorted(e["amountCentavos"] for e in sent) == [40_000, 60_000] and {e["document"] for e in sent} == {j["number"]}


def test_service_work_is_refused_when_switched_off(client, ana, monkeypatch):
    from modules.crm.auth import company as company_mod
    monkeypatch.setattr(company_mod, "feature_on", lambda settings, slug, key: key not in ("appointments", "job_orders"))
    assert client.get("/appointments", headers=ana).status_code == 403
    assert client.get("/job-orders", headers=ana).status_code == 403
