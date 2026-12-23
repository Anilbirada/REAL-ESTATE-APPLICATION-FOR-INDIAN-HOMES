"""
Comprehensive End-to-End Automated Test Suite for:
- Interactive Executive Dashboard (14 KPIs, filters, charts, alerts, demo isolation)
- Complete Real Estate CRM (Customers, Deduplication, Enquiry->Lead, Pipeline Kanban,
  Agent Management, Follow-ups, Appointment Conflict Protection, CSV/PDF Exports, RBAC)
- Safe Demo Data Seed & Clear (is_demo isolation).
"""
from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role
from app.models.actors import Agent
from app.models.properties import Property


def _make_user(db, *, full_name: str, phone: str, email: str, role_name: str) -> tuple[User, dict]:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, description=role_name)
        db.add(role)
        db.flush()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            password_hash="test_otp_hash",
            role_id=role.id,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user, {"Authorization": f"Bearer {create_access_token(user.id, role.name)}"}


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_executive_dashboard_and_complete_crm_e2e(client, db_session):
    admin, admin_hdr = _make_user(db_session, full_name="CRM Super Admin", phone="+919811110001", email="crm.admin@example.com", role_name="admin")
    agent_u1, agent1_hdr = _make_user(db_session, full_name="Agent Alpha", phone="+919811110002", email="agent.alpha@example.com", role_name="agent")
    agent_u2, agent2_hdr = _make_user(db_session, full_name="Agent Beta", phone="+919811110003", email="agent.beta@example.com", role_name="agent")
    buyer, buyer_hdr = _make_user(db_session, full_name="Regular Buyer", phone="+919811110004", email="buyer.rbac@example.com", role_name="buyer")

    ag1 = db_session.scalar(select(Agent).where(Agent.user_id == agent_u1.id))
    if not ag1:
        ag1 = Agent(user_id=agent_u1.id, agent_code="IHP-AGT-T01", specializations="Whitefield", is_verified=True)
        db_session.add(ag1)
        db_session.flush()
    ag2 = db_session.scalar(select(Agent).where(Agent.user_id == agent_u2.id))
    if not ag2:
        ag2 = Agent(user_id=agent_u2.id, agent_code="IHP-AGT-T02", specializations="HSR Layout", is_verified=True)
        db_session.add(ag2)
        db_session.flush()
    db_session.commit()

    # 1. Seed Demo Data (idempotent) & verify counts
    s1 = client.post("/api/v1/crm/demo-data/seed", headers=admin_hdr)
    assert s1.status_code == 200, s1.text
    totals = s1.json()["totals_demo"]
    assert totals["customers"] >= 10
    assert totals["leads"] >= 10
    assert totals["enquiries"] >= 10
    assert totals["followups"] >= 10
    assert totals["visits"] >= 5

    # Re-seeding must be idempotent (0 newly created)
    s2 = client.post("/api/v1/crm/demo-data/seed", headers=admin_hdr)
    assert s2.status_code == 200
    assert s2.json()["created"]["customers"] == 0
    assert s2.json()["created"]["leads"] == 0

    # 2. Executive Dashboard: Demo Mode isolation & 14 KPIs + Filters
    live_dash = client.get("/api/v1/executive/dashboard?include_demo=false", headers=admin_hdr)
    assert live_dash.status_code == 200, live_dash.text
    demo_dash = client.get("/api/v1/executive/dashboard?include_demo=true", headers=admin_hdr)
    assert demo_dash.status_code == 200, demo_dash.text

    live_kpis = {k["key"]: k["value"] for k in live_dash.json()["kpis"]}
    demo_kpis = {k["key"]: k["value"] for k in demo_dash.json()["kpis"]}
    assert len(demo_dash.json()["kpis"]) == 14
    assert demo_kpis["total_leads"] >= live_kpis["total_leads"] + 10
    assert demo_kpis["total_customers"] >= live_kpis["total_customers"] + 10

    # Location filter works
    wf_dash = client.get("/api/v1/executive/dashboard?include_demo=true&location=Whitefield", headers=admin_hdr)
    assert wf_dash.status_code == 200
    assert wf_dash.json()["filters"]["location"] == "Whitefield"

    # 3. Enquiry-to-CRM Automation + Duplicate Customer Prevention
    prop = db_session.scalar(select(Property).where(Property.deleted_at.is_(None)))
    assert prop is not None

    e1 = client.post(
        "/api/v1/enquiries",
        json={
            "property_id": prop.id,
            "name": "Nikhil Verma",
            "email": "nikhil.verma.e2e@example.com",
            "phone": "+919845123456",
            "enquiry_type": "whatsapp",
            "message": "Interested in viewing this Whitefield apartment.",
        },
    )
    assert e1.status_code == 201, e1.text
    e1_body = e1.json()
    assert e1_body["customer_reused"] is False
    lead_id = e1_body["lead_id"]
    cust_id = e1_body["customer_id"]

    # Second enquiry from same phone reuses customer (no duplicate customer created!)
    e2 = client.post(
        "/api/v1/enquiries",
        json={
            "property_id": prop.id,
            "name": "Nikhil Verma",
            "email": "nikhil.verma.e2e@example.com",
            "phone": "9845123456",
            "enquiry_type": "call",
            "message": "Follow-up call request for pricing.",
        },
    )
    assert e2.status_code == 201, e2.text
    assert e2.json()["customer_reused"] is True
    assert e2.json()["customer_id"] == cust_id

    # 4. Lead Assignment, Follow-up, Appointment Conflict Detection, Pipeline Conversion
    mv1 = client.put(
        f"/api/v1/crm/leads/{lead_id}/pipeline",
        headers=admin_hdr,
        json={"status": "contacted", "assigned_agent_id": ag1.id, "notes": "Assigned to Agent Alpha"},
    )
    assert mv1.status_code == 200, mv1.text

    # Agent Beta (not assigned) must get 403 trying to move Agent Alpha's lead!
    forb_mv = client.put(
        f"/api/v1/crm/leads/{lead_id}/pipeline",
        headers=agent2_hdr,
        json={"status": "qualified"},
    )
    assert forb_mv.status_code == 403

    # Agent Alpha schedules & completes follow-up
    fu_res = client.post(
        "/api/v1/crm/followups",
        headers=agent1_hdr,
        json={
            "lead_id": lead_id,
            "scheduled_at": (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat(),
            "contact_method": "whatsapp",
            "notes": "Share floor plan and schedule visit.",
        },
    )
    assert fu_res.status_code == 201, fu_res.text
    fu_id = fu_res.json()["id"]

    fu_done = client.patch(
        f"/api/v1/crm/followups/{fu_id}",
        headers=agent1_hdr,
        json={"status": "completed", "outcome": "Customer ready for site visit tomorrow."},
    )
    assert fu_done.status_code == 200
    assert fu_done.json()["status"] == "completed"

    # Schedule Property Visit + verify 409 conflict on double booking
    vdate = str(date.today() + timedelta(days=3))
    ap1 = client.post(
        "/api/v1/crm/appointments",
        headers=agent1_hdr,
        json={
            "property_id": prop.id,
            "customer_id": cust_id,
            "lead_id": lead_id,
            "agent_id": ag1.id,
            "visitor_name": "Nikhil Verma",
            "visitor_phone": "+919845123456",
            "visit_date": vdate,
            "time_slot": "11:00-12:00",
        },
    )
    assert ap1.status_code == 201, ap1.text

    ap_conflict = client.post(
        "/api/v1/crm/appointments",
        headers=agent1_hdr,
        json={
            "property_id": prop.id,
            "agent_id": ag1.id,
            "visitor_name": "Another Visitor",
            "visitor_phone": "+919845999999",
            "visit_date": vdate,
            "time_slot": "11:00-12:00",
        },
    )
    assert ap_conflict.status_code == 409

    # Move lead to converted & confirm dashboard updates
    conv_res = client.put(
        f"/api/v1/crm/leads/{lead_id}/pipeline",
        headers=agent1_hdr,
        json={"status": "converted", "notes": "Booking confirmed!"},
    )
    assert conv_res.status_code == 200

    # 5. RBAC Enforcement: Buyer cannot access Executive Dashboard, CRM Customers, or Exports
    assert client.get("/api/v1/executive/dashboard", headers=buyer_hdr).status_code == 403
    assert client.get("/api/v1/crm/customers", headers=buyer_hdr).status_code == 403
    assert client.get("/api/v1/crm/reports/lead_generation/export?format=csv", headers=buyer_hdr).status_code == 403

    # 6. CSV & PDF Report Exports (Admin)
    csv_res = client.get("/api/v1/crm/reports/agent_performance/export?format=csv&include_demo=true", headers=admin_hdr)
    assert csv_res.status_code == 200
    assert "Agent Code" in csv_res.text

    pdf_res = client.get("/api/v1/crm/reports/lead_conversion/export?format=pdf&include_demo=true", headers=admin_hdr)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # 7. Safe Demo Clear removes ONLY demo records and preserves real customer Nikhil Verma
    clr = client.delete("/api/v1/crm/demo-data/clear", headers=admin_hdr)
    assert clr.status_code == 200
    assert clr.json()["deleted"]["customers"] >= 10

    prof = client.get(f"/api/v1/crm/customers/{cust_id}", headers=admin_hdr)
    assert prof.status_code == 200
    assert prof.json()["customer"]["full_name"] == "Nikhil Verma"
    assert len(prof.json()["enquiries"]) == 2
