"""
End-to-End Real-World Acceptance Test (Section 20):
London NRI Owner -> Bengaluru Apartment -> Verification -> Tenant Approval ->
Rental Agreement -> WhatsApp Invite -> Remote Owner & Tenant Signing ->
Karnataka e-Stamp & Immutable Final PDF -> Monthly Rent -> Electrical Repair
Quotation Threshold -> Owner Expense Approval -> Service Provider Portal ->
Owner Completion Approval -> INR + GBP Financial Statement & PDF ->
Immutable Live Property Activity Timeline + Strict RBAC.
"""
from datetime import date, timedelta
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


def _create_user_with_token(db, *, full_name: str, phone: str, role_name: str, email: str) -> tuple[User, dict]:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, description=f"{role_name} role")
        db.add(role)
        db.flush()
    user = db.scalar(select(User).where(User.phone == phone))
    if not user:
        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            password_hash="otp_only_test_hash",
            role_id=role.id,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    token = create_access_token(user.id, role.name)
    return user, {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_london_to_bengaluru_full_nri_lifecycle_and_rbac(client, db_session):
    owner, owner_hdr = _create_user_with_token(
        db_session,
        full_name="Arjun Deshmukh (London NRI)",
        phone="+447700900411",
        role_name="owner",
        email="arjun.london.e2e@example.com",
    )
    admin, admin_hdr = _create_user_with_token(
        db_session,
        full_name="Bengaluru Ops Admin",
        phone="+919800001122",
        role_name="admin",
        email="ops.admin.e2e@example.com",
    )
    provider, provider_hdr = _create_user_with_token(
        db_session,
        full_name="SparkFix Electricals Bengaluru",
        phone="+919800002233",
        role_name="agent",
        email="sparkfix.provider.e2e@example.com",
    )
    outsider, outsider_hdr = _create_user_with_token(
        db_session,
        full_name="Unrelated Outsider",
        phone="+919800003344",
        role_name="buyer",
        email="outsider.e2e@example.com",
    )

    # 1. London owner registers Bengaluru apartment for NRI Property Management
    res = client.post(
        "/api/v1/property-management/owner/properties",
        headers=owner_hdr,
        json={
            "property_title": "Prestige Lakeside 3BHK — Whitefield",
            "property_type": "apartment",
            "locality": "Whitefield",
            "address": "Tower B, Flat 1204, Prestige Lakeside, Whitefield, Bengaluru 560066",
            "pincode": "560066",
            "country_of_residence": "United Kingdom",
            "preferred_comm_channel": "whatsapp",
            "monthly_expected_rent_inr": 52000,
        },
    )
    assert res.status_code == 201, res.text
    case_id = res.json()["id"]

    # 2. Owner configures overseas contact & expense authority threshold (₹5,000)
    ctrl_res = client.put(
        f"/api/v1/property-management/owner/properties/{case_id}/controls",
        headers=owner_hdr,
        json={
            "auto_approve_budget_inr": 2000,
            "approval_threshold_inr": 5000,
            "emergency_maintenance_allowed": True,
            "country_of_residence": "United Kingdom",
            "overseas_address": "18 Marsh Wall, Canary Wharf, London E14 9SH, UK",
            "overseas_phone": "+44 7700 900411",
            "preferred_comm_channel": "whatsapp",
        },
    )
    assert ctrl_res.status_code == 200, ctrl_res.text
    assert ctrl_res.json()["approval_threshold_inr"] == 5000.0

    # 3. Admin verifies property ownership
    ver_res = client.post(
        f"/api/v1/admin/property-management/cases/{case_id}/verify",
        headers=admin_hdr,
    )
    assert ver_res.status_code == 200, ver_res.text
    assert ver_res.json()["ownership_verified"] is True

    # 4. Admin adds verified tenant candidate & London owner approves remotely
    t_res = client.post(
        "/api/v1/admin/property-management/tenants",
        headers=admin_hdr,
        json={
            "case_id": case_id,
            "full_name": "Rohan Kulkarni",
            "phone": "+919845098450",
            "email": "rohan.kulkarni@example.com",
            "lease_start_date": str(date.today()),
            "lease_end_date": str(date.today() + timedelta(days=330)),
            "monthly_rent_inr": 52000,
            "security_deposit_inr": 250000,
            "verification_status": "verified",
        },
    )
    assert t_res.status_code == 201, t_res.text
    tenant_id = t_res.json()["id"]

    dec_res = client.post(
        f"/api/v1/property-management/owner/tenants/{tenant_id}/decision",
        headers=owner_hdr,
        json={"decision": "approve", "notes": "Approved remotely from London."},
    )
    assert dec_res.status_code == 200, dec_res.text
    assert dec_res.json()["owner_approval_status"] == "approved"

    # 5. Admin creates rental agreement & prepares WhatsApp invite
    ag_res = client.post(
        "/api/v1/admin/rental-agreements",
        headers=admin_hdr,
        json={
            "case_id": case_id,
            "owner_user_id": owner.id,
            "owner_name": owner.full_name,
            "owner_email": owner.email,
            "owner_phone": owner.phone,
            "tenant_name": "Rohan Kulkarni",
            "tenant_email": "rohan.kulkarni@example.com",
            "tenant_phone": "+919845098450",
            "property_address": "Tower B, Flat 1204, Prestige Lakeside, Whitefield, Bengaluru 560066",
            "monthly_rent_inr": 52000,
            "security_deposit_inr": 250000,
            "start_date": str(date.today()),
            "end_date": str(date.today() + timedelta(days=330)),
        },
    )
    assert ag_res.status_code == 201, ag_res.text
    ag = ag_res.json()
    ag_id = ag["id"]
    owner_token = next(s["signing_path"].split("/")[-1] for s in ag["signers"] if s["role"] == "owner")
    tenant_token = next(s["signing_path"].split("/")[-1] for s in ag["signers"] if s["role"] == "tenant")

    wa_res = client.post(
        f"/api/v1/admin/rental-agreements/{ag_id}/send-whatsapp",
        headers=admin_hdr,
        json={"signer_role": "owner", "base_url": "https://indian-homes.vercel.app"},
    )
    assert wa_res.status_code == 200, wa_res.text
    wa_body = wa_res.json()
    assert "sign-agreement/" in wa_body["signing_url"]
    assert wa_body["whatsapp_deep_link"].startswith("https://wa.me/")
    assert wa_body["sent_via_api"] is False  # Honest fallback when Meta token is not configured

    # 6. London owner approves agreement & signs remotely, then tenant signs separately
    app_res = client.post(
        f"/api/v1/rental-agreements/{ag_id}/owner-approval",
        headers=owner_hdr,
        json={"decision": "approve"},
    )
    assert app_res.status_code == 200, app_res.text

    fake_sig = "data:image/png;base64," + ("A" * 40)
    s1 = client.post(
        f"/api/v1/signing/{owner_token}/sign",
        json={"consent_accepted": True, "signature_image_b64": fake_sig, "expected_version": 1},
    )
    assert s1.status_code == 200, s1.text

    s2 = client.post(
        f"/api/v1/signing/{tenant_token}/sign",
        json={"consent_accepted": True, "signature_image_b64": fake_sig, "expected_version": 1},
    )
    assert s2.status_code == 200, s2.text
    assert s2.json()["agreement_status"] == "ready_for_finalisation"

    # 7. Admin completes e-Stamp formalities & finalises immutable PDF
    leg_res = client.patch(
        f"/api/v1/admin/rental-agreements/{ag_id}/legal-formalities",
        headers=admin_hdr,
        json={
            "estamp_status": "completed",
            "estamp_reference": "IN-KA-2026-99887766",
            "stamp_duty_inr": 500,
        },
    )
    assert leg_res.status_code == 200, leg_res.text

    fin_res = client.post(
        f"/api/v1/admin/rental-agreements/{ag_id}/finalise",
        headers=admin_hdr,
    )
    assert fin_res.status_code == 200, fin_res.text
    assert fin_res.json()["status"] == "completed"

    # Finalised agreement must be immutable (409)
    mut_res = client.put(
        f"/api/v1/admin/rental-agreements/{ag_id}",
        headers=admin_hdr,
        json={"monthly_rent_inr": 55000},
    )
    assert mut_res.status_code == 409

    # 8. Admin records monthly rent received
    rent_res = client.post(
        "/api/v1/admin/property-management/rent-records",
        headers=admin_hdr,
        json={
            "case_id": case_id,
            "tenant_id": tenant_id,
            "billing_month": "2026-12",
            "due_date": str(date.today()),
            "amount_inr": 52000,
            "paid_amount_inr": 52000,
            "status": "paid",
            "payment_reference": "UTR-HDFC-20261205",
        },
    )
    assert rent_res.status_code == 201, rent_res.text

    # 9. Electrical repair needed -> quote ₹8,500 (> ₹5,000 threshold) -> held for owner approval
    m_res = client.post(
        "/api/v1/property-management/owner/maintenance",
        headers=owner_hdr,
        json={
            "case_id": case_id,
            "category": "Electrical Repairs",
            "title": "Main DB MCB & Inverter Rewiring",
            "description": "Replace tripped 32A MCB and inspect kitchen sockets.",
        },
    )
    assert m_res.status_code == 201, m_res.text
    maint_id = m_res.json()["id"]

    hold_res = client.post(
        f"/api/v1/admin/property-management/maintenance/{maint_id}/assign-provider",
        headers=admin_hdr,
        json={"provider_user_id": provider.id, "estimated_cost_inr": 8500},
    )
    assert hold_res.status_code == 200, hold_res.text
    assert hold_res.json()["owner_approval_required"] is True
    assert hold_res.json()["status"] == "awaiting_owner_approval"

    # London owner approves the ₹8,500 quotation
    exp_res = client.post(
        f"/api/v1/property-management/owner/maintenance/{maint_id}/approve-expense",
        headers=owner_hdr,
    )
    assert exp_res.status_code == 200, exp_res.text

    # Now admin assigns service provider successfully
    asgn_res = client.post(
        f"/api/v1/admin/property-management/maintenance/{maint_id}/assign-provider",
        headers=admin_hdr,
        json={"provider_user_id": provider.id, "estimated_cost_inr": 8500},
    )
    assert asgn_res.status_code == 200, asgn_res.text
    assert asgn_res.json()["status"] == "assigned"

    # 10. Service Provider Portal RBAC & completion workflow
    # Outsider sees 0 jobs and gets 403 on update
    out_jobs = client.get("/api/v1/property-management/provider/jobs", headers=outsider_hdr)
    assert out_jobs.status_code == 200
    assert all(j["id"] != maint_id for j in out_jobs.json())
    out_upd = client.post(
        f"/api/v1/property-management/provider/jobs/{maint_id}/update",
        headers=outsider_hdr,
        json={"action": "start_work"},
    )
    assert out_upd.status_code == 403

    # Assigned provider accepts, starts, and submits completion + final invoice ₹8,200
    p_jobs = client.get("/api/v1/property-management/provider/jobs", headers=provider_hdr)
    assert p_jobs.status_code == 200
    assert any(j["id"] == maint_id for j in p_jobs.json())

    for payload in [
        {"action": "accept"},
        {"action": "start_work"},
        {
            "action": "submit_completion",
            "final_invoice_inr": 8200,
            "completion_notes": "Replaced 32A MCB & verified all sockets. Before/after photos uploaded.",
            "after_photos": ["/uploads/after_mcb_1.jpg"],
        },
    ]:
        upd = client.post(
            f"/api/v1/property-management/provider/jobs/{maint_id}/update",
            headers=provider_hdr,
            json=payload,
        )
        assert upd.status_code == 200, upd.text

    # Owner reviews and approves completion -> ticket closes
    rev_res = client.post(
        f"/api/v1/property-management/owner/maintenance/{maint_id}/review-completion",
        headers=owner_hdr,
        json={"decision": "approve_close", "notes": "Great work, verified photos from London."},
    )
    assert rev_res.status_code == 200, rev_res.text
    assert rev_res.json()["status"] == "closed"

    # 11. Financial Statement (INR official + GBP indicative) & PDF download
    fin_stmt = client.get(
        "/api/v1/property-management/owner/financial-statement",
        headers=owner_hdr,
    )
    assert fin_stmt.status_code == 200, fin_stmt.text
    stmt = fin_stmt.json()
    assert stmt["accounting_currency"] == "INR"
    assert stmt["summary_inr"]["rent_received_inr"] == 52000.0
    assert stmt["summary_inr"]["maintenance_expenses_inr"] == 8200.0
    assert stmt["summary_inr"]["net_rental_income_inr"] == 43800.0
    assert stmt["indicative_fx_estimates"]["GBP"]["net_rental_income"] > 0

    pdf_res = client.get(
        "/api/v1/property-management/owner/financial-statement/pdf",
        headers=owner_hdr,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"].startswith("application/pdf")
    assert pdf_res.content[:4] == b"%PDF"

    # 12. Live Immutable Property Activity Timeline captures the complete journey
    tl_res = client.get(
        f"/api/v1/property-management/timeline?case_id={case_id}",
        headers=owner_hdr,
    )
    assert tl_res.status_code == 200, tl_res.text
    events = tl_res.json()
    event_types = {e["event_type"] for e in events}
    expected = {
        "property.registered",
        "property.ownership_verified",
        "tenant.application_added",
        "tenant.owner_approved",
        "agreement.created",
        "agreement.whatsapp_invite",
        "owner.approved",
        "agreement.signed",
        "legal.formalities_updated",
        "agreement.finalised",
        "rent.recorded",
        "maintenance.expense_approved",
        "maintenance.provider_assigned",
        "provider.submit_completion",
        "maintenance.approve_close",
    }
    missing = expected - event_types
    assert not missing, f"Missing timeline events: {missing}"

    # Outsider cannot view owner's property timeline or agreement PDF
    assert client.get(f"/api/v1/property-management/timeline?case_id={case_id}", headers=outsider_hdr).status_code == 403
    assert client.get(f"/api/v1/rental-agreements/{ag_id}/pdf", headers=outsider_hdr).status_code == 403
    assert client.get("/api/v1/property-management/timeline").status_code == 401
