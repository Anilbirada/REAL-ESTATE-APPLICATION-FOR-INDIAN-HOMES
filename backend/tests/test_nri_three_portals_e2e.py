"""
End-to-End 3-Portal Integration Test (NRI Owner + Admin + Tenant):
- Zero-Brokerage Management Plans (default 3 plans, admin fee edit, owner fee-lock snapshot)
- Dynamic 12-Step NRI Guidance & Next-Step Card progression
- Tenant Portal (available properties -> rental application -> strict tenant RBAC isolation ->
  rent payment reference does NOT auto-mark paid)
- Support Tickets / Renewal / Complaint workflow (owner/tenant create -> admin resolve)
"""
from datetime import date, timedelta
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


def _make_user(db, *, email: str, full_name: str, phone: str, role_name: str) -> tuple[User, dict]:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, description=role_name)
        db.add(role)
        db.flush()
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        u = User(
            full_name=full_name,
            email=email,
            phone=phone,
            password_hash="otp_test_hash",
            role_id=role.id,
            is_active=True,
            is_verified=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    return u, {"Authorization": f"Bearer {create_access_token(u.id, role.name)}"}


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_three_portals_plans_guidance_and_tenant_isolation(client, db_session):
    owner, owner_hdr = _make_user(db_session, email="nri3p.owner@example.com", full_name="NRI Owner ThreePortal", phone="+447700909901", role_name="owner")
    admin, admin_hdr = _make_user(db_session, email="nri3p.admin@example.com", full_name="Admin ThreePortal", phone="+919833330001", role_name="admin")
    tenant1, tenant1_hdr = _make_user(db_session, email="nri3p.tenant1@example.com", full_name="Tenant One", phone="+919833330002", role_name="tenant")
    tenant2, tenant2_hdr = _make_user(db_session, email="nri3p.tenant2@example.com", full_name="Tenant Two", phone="+919833330003", role_name="tenant")

    # 1. Public zero-brokerage plans endpoint returns 3 plans
    plans_res = client.get("/api/v1/property-management/plans")
    assert plans_res.status_code == 200
    plans = plans_res.json()["plans"]
    assert len(plans) >= 3
    plan = plans[0]
    original_fee = plan["monthly_fee_inr"]

    # 2. Initial dynamic guidance tells owner to enroll property
    g1 = client.get("/api/v1/property-management/owner/guidance", headers=owner_hdr)
    assert g1.status_code == 200
    assert g1.json()["total_steps"] == 12
    assert g1.json()["next_step"]["tab"] == "properties"

    # 3. Owner enrolls Bengaluru property & admin verifies ownership
    p_res = client.post(
        "/api/v1/property-management/owner/properties",
        headers=owner_hdr,
        json={
            "property_title": "Sobha Dream Acres 2BHK — Panathur",
            "property_type": "apartment",
            "locality": "Whitefield",
            "address": "Wing 4, Flat 902, Sobha Dream Acres, Bengaluru 560103",
            "country_of_residence": "United Kingdom",
            "monthly_expected_rent_inr": 32000,
        },
    )
    assert p_res.status_code == 201
    case_id = p_res.json()["id"]

    assert client.post(f"/api/v1/admin/property-management/cases/{case_id}/verify", headers=admin_hdr).status_code == 200

    # 4. Owner must explicitly accept terms to subscribe; fee is locked even if admin later changes plan price
    bad_sub = client.post(
        "/api/v1/property-management/owner/plans/subscribe",
        headers=owner_hdr,
        json={"case_id": case_id, "plan_id": plan["id"], "terms_accepted": False},
    )
    assert bad_sub.status_code == 400

    sub_res = client.post(
        "/api/v1/property-management/owner/plans/subscribe",
        headers=owner_hdr,
        json={"case_id": case_id, "plan_id": plan["id"], "terms_accepted": True},
    )
    assert sub_res.status_code == 201, sub_res.text
    assert sub_res.json()["agreed_monthly_fee_inr"] == original_fee

    # Admin updates plan monthly fee without code; existing owner subscription retains locked agreed fee
    upd_plan = client.put(
        f"/api/v1/admin/property-management/plans/{plan['id']}",
        headers=admin_hdr,
        json={
            "name": plan["name"],
            "tagline": plan["tagline"],
            "monthly_fee_inr": original_fee + 500,
            "gst_pct": 18,
            "inclusions": plan["inclusions"],
            "exclusions": plan["exclusions"],
            "is_active": True,
        },
    )
    assert upd_plan.status_code == 200
    subs = client.get("/api/v1/property-management/owner/subscriptions", headers=owner_hdr).json()
    assert subs[0]["agreed_monthly_fee_inr"] == original_fee

    # 5. Tenant 1 sees verified property in Tenant Portal and submits rental application
    tp1 = client.get("/api/v1/tenant-portal/overview", headers=tenant1_hdr)
    assert tp1.status_code == 200
    assert any(c["case_id"] == case_id for c in tp1.json()["available_properties"])

    app_res = client.post(
        "/api/v1/tenant-portal/applications",
        headers=tenant1_hdr,
        json={"case_id": case_id, "employer_name": "Infosys Bengaluru", "monthly_income_inr": 140000, "occupants_count": 2},
    )
    assert app_res.status_code == 201, app_res.text

    # Strict Tenant RBAC: Tenant 2 must NOT see Tenant 1's application
    tp2 = client.get("/api/v1/tenant-portal/overview", headers=tenant2_hdr)
    assert tp2.status_code == 200
    assert len(tp2.json()["applications"]) == 0

    # 6. Admin onboards Tenant 1 & creates pending rent record; Tenant 1 submits UTR reference (stays pending until admin reconciles)
    assert client.post(
        "/api/v1/admin/property-management/tenants",
        headers=admin_hdr,
        json={"case_id": case_id, "full_name": tenant1.full_name, "phone": tenant1.phone, "email": tenant1.email, "monthly_rent_inr": 32000, "security_deposit_inr": 150000, "verification_status": "verified"},
    ).status_code == 201
    r_res = client.post(
        "/api/v1/admin/property-management/rent-records",
        headers=admin_hdr,
        json={"case_id": case_id, "billing_month": "2026-12", "due_date": str(date.today() + timedelta(days=5)), "amount_inr": 32000, "status": "pending"},
    )
    assert r_res.status_code == 201
    rent_id = r_res.json()["id"]

    # Tenant 2 gets 403 trying to submit payment reference for Tenant 1's lease
    assert client.post(f"/api/v1/tenant-portal/rent/{rent_id}/submit-reference", headers=tenant2_hdr, json={"payment_reference": "UTR-FAKE-999"}).status_code == 403

    # Tenant 1 submits UTR -> status remains 'pending' (never auto-paid)
    ref_res = client.post(f"/api/v1/tenant-portal/rent/{rent_id}/submit-reference", headers=tenant1_hdr, json={"payment_reference": "UTR-ICICI-20261223"})
    assert ref_res.status_code == 200
    assert ref_res.json()["status"] == "pending"

    # 7. Support ticket & Renewal workflow (Owner creates -> Admin responds & resolves)
    tkt = client.post(
        "/api/v1/property-management/support-tickets",
        headers=owner_hdr,
        json={"case_id": case_id, "category": "renewal_request", "subject": "Renew lease for 11 months", "description": "Please prepare 5% rent escalation draft."},
    )
    assert tkt.status_code == 201
    tkt_id = tkt.json()["id"]

    res_tkt = client.patch(
        f"/api/v1/admin/property-management/support-tickets/{tkt_id}",
        headers=admin_hdr,
        json={"status": "resolved", "admin_response": "Renewal draft prepared and shared."},
    )
    assert res_tkt.status_code == 200
    assert res_tkt.json()["status"] == "resolved"
