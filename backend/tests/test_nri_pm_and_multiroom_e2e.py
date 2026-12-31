"""
End-to-End Automated Tests for:
1. NRI & Property Management (International Enquiry, Partner Approval Gate, Owner Private Vault Isolation)
2. Remote Rental Agreement Lifecycle (Create, Draft PDF, Owner Explicit Approval, Remote Canvas Sign Owner + Tenant, Karnataka e-Stamp, Immutable Finalise PDF, 409 Edit Guard)
3. Short-Term Stay Multi-Room Tiered Pricing (1=₹299, 2=₹499, 3=₹699; [2,3]=₹1,198), Pay at Property, and Backend-Enforced Post-Confirmation Contact Visibility
"""
from datetime import datetime, date, timedelta, timezone
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _make_user(db_session, *, full_name: str, phone: str, role_name: str):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    u = db_session.scalar(select(User).where(User.normalized_mobile == phone))
    if not u:
        u = User(
            full_name=full_name,
            phone=phone,
            normalized_mobile=phone,
            role_id=role.id,
            is_active=True,
            is_verified=True,
            mobile_verified=True,
            account_status="active",
        )
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)
    token = create_access_token(u.id, role_name)
    return u, {"Authorization": f"Bearer {token}"}


def test_nri_property_management_and_remote_rental_agreement_e2e(client, db_session):
    _, admin_h = _make_user(db_session, full_name="PM Admin", phone="+919900223301", role_name="admin")
    owner, owner_h = _make_user(db_session, full_name="London NRI Owner", phone="+919900223302", role_name="owner")
    _, other_h = _make_user(db_session, full_name="Unauthorized User", phone="+919900223303", role_name="buyer")

    # 1. Public International Enquiry (+44 UK)
    enq = client.post(
        "/api/v1/property-management/enquiries",
        json={
            "full_name": "Rajesh London NRI",
            "country_code": "+44",
            "mobile_number": "7700900123",
            "email": "rajesh.london@example.com",
            "property_location": "Whitefield, Bengaluru",
            "property_type": "Apartment",
            "required_service": "Complete Property Management",
        },
    )
    assert enq.status_code == 201, enq.text
    assert enq.json()["enquiry_code"].startswith("IHP-PM-")

    # 2. Owner registers managed property & uploads private ownership document
    case_res = client.post(
        "/api/v1/property-management/owner/properties",
        headers=owner_h,
        json={
            "property_title": "Whitefield Prestige 3BHK",
            "locality": "Whitefield",
            "address": "ITPL Main Rd, Whitefield, Bengaluru 560066",
            "country_of_residence": "United Kingdom",
            "monthly_expected_rent_inr": 45000,
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    doc_res = client.post(
        f"/api/v1/property-management/documents/upload?case_id={case_id}&category=sale_deed&title=SaleDeed.pdf",
        headers=owner_h,
        files={"file": ("SaleDeed.pdf", b"%PDF-1.4 sale-deed", "application/pdf")},
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.json()["id"]

    # Unauthorized user CANNOT download owner's private document
    assert client.get(f"/api/v1/property-management/documents/{doc_id}/download", headers=other_h).status_code == 403
    assert client.get(f"/api/v1/property-management/documents/{doc_id}/download", headers=owner_h).status_code == 200

    # 3. Partner approval gate: pending partner CANNOT be assigned to maintenance
    ptr = client.post(
        "/api/v1/property-management/partners/apply",
        json={
            "full_name": "BLR Plumbing Pro",
            "mobile_number": "9845012345",
            "email": "plumber@example.com",
            "service_category": "Plumbing",
            "city": "Bengaluru",
            "experience_years": 5,
        },
    )
    assert ptr.status_code == 201
    ptr_id = ptr.json()["id"]

    m_req = client.post(
        "/api/v1/property-management/owner/maintenance",
        headers=owner_h,
        json={"case_id": case_id, "category": "Plumbing", "title": "Kitchen Sink Leak", "description": "Minor pipe leak under sink."},
    )
    assert m_req.status_code == 201
    m_id = m_req.json()["id"]

    # Pending partner blocked
    assert client.patch(
        f"/api/v1/admin/property-management/maintenance/{m_id}",
        headers=admin_h,
        json={"assigned_partner_id": ptr_id},
    ).status_code == 400

    # Approve partner -> assignment succeeds
    assert client.patch(
        f"/api/v1/admin/property-management/partners/{ptr_id}",
        headers=admin_h,
        json={"status": "approved"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/admin/property-management/maintenance/{m_id}",
        headers=admin_h,
        json={"assigned_partner_id": ptr_id, "status": "assigned"},
    ).status_code == 200

    # 4. Complete Remote Rental Agreement & Digital Signature Lifecycle
    ag_res = client.post(
        "/api/v1/admin/rental-agreements",
        headers=admin_h,
        json={
            "case_id": case_id,
            "owner_user_id": owner.id,
            "owner_name": "London NRI Owner",
            "owner_phone": "+447700900123",
            "tenant_name": "Bengaluru IT Tenant",
            "tenant_phone": "+919845099999",
            "property_address": "Prestige Shantiniketan, Whitefield, Bengaluru 560066",
            "monthly_rent_inr": 45000,
            "security_deposit_inr": 200000,
            "start_date": str(date.today()),
            "end_date": str(date.today() + timedelta(days=330)),
        },
    )
    assert ag_res.status_code == 201, ag_res.text
    ag = ag_res.json()
    ag_id = ag["id"]
    owner_token = next(s["signing_token"] for s in ag["signers"] if s["role"] == "owner")
    tenant_token = next(s["signing_token"] for s in ag["signers"] if s["role"] == "tenant")

    # Draft PDF renders genuine %PDF-1.4
    pdf_draft = client.get(f"/api/v1/rental-agreements/{ag_id}/pdf", headers=owner_h)
    assert pdf_draft.status_code == 200
    assert pdf_draft.content.startswith(b"%PDF-1.4")

    # Signing BEFORE owner explicit approval MUST fail with 400
    sig_payload = {"consent_accepted": True, "signature_image_b64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB"}
    assert client.post(f"/api/v1/signing/{owner_token}/sign", json=sig_payload).status_code == 400

    # Owner explicitly approves v1
    ap = client.post(f"/api/v1/rental-agreements/{ag_id}/owner-approval", headers=owner_h, json={"decision": "approve"})
    assert ap.status_code == 200
    assert ap.json()["status"] == "awaiting_owner_signature"

    # Owner & Tenant sign remotely
    assert client.post(f"/api/v1/signing/{owner_token}/sign", json=sig_payload).status_code == 200
    s2 = client.post(f"/api/v1/signing/{tenant_token}/sign", json=sig_payload)
    assert s2.status_code == 200
    assert s2.json()["agreement_status"] == "ready_for_finalisation"

    # Karnataka e-Stamp recorded & Admin finalises immutable PDF
    assert client.patch(
        f"/api/v1/admin/rental-agreements/{ag_id}/legal-formalities",
        headers=admin_h,
        json={"estamp_status": "completed", "estamp_reference": "KA-EST-2026-8891", "stamp_duty_inr": 500},
    ).status_code == 200

    fin = client.post(f"/api/v1/admin/rental-agreements/{ag_id}/finalise", headers=admin_h)
    assert fin.status_code == 200
    assert fin.json()["status"] == "completed"

    # Finalised agreement CANNOT be silently edited (409)
    assert client.put(f"/api/v1/admin/rental-agreements/{ag_id}", headers=admin_h, json={"monthly_rent_inr": 50000}).status_code == 409


def test_short_term_stay_multiroom_tiered_pricing_and_contact_visibility(client, db_session):
    _, admin_h = _make_user(db_session, full_name="STS Admin", phone="+919900223310", role_name="admin")
    _, buyer_h = _make_user(db_session, full_name="STS Guest", phone="+919900223311", role_name="buyer")

    # Create a 5-unit stay so 2-room allocation fits
    r_stay = client.post(
        "/api/v1/admin/short-term-stays",
        headers=admin_h,
        json={
            "title": "HSR Layout Multi-Room Short Stay",
            "description": "Clean hourly & daily accommodation near HSR Layout tech corridor.",
            "stay_type": "boutique_room",
            "locality": "HSR Layout",
            "address": "27th Main, Sector 1, HSR Layout, Bengaluru 560102",
            "pincode": "560102",
            "hourly_rate_inr": 299,
            "daily_rate_inr": 1499,
            "min_hours": 2,
            "cleaning_fee_inr": 0,
            "max_guests": 6,
            "rooms": [
                {"room_name": "Standard AC Room", "room_type": "deluxe", "max_guests": 6, "hourly_rate_inr": 299, "daily_rate_inr": 1499, "total_units": 5}
            ],
        },
    )
    assert r_stay.status_code == 201, r_stay.text
    stay = r_stay.json()
    room_id = stay["rooms"][0]["id"]

    ci = (datetime.now(timezone.utc) + timedelta(days=3)).replace(minute=0, second=0, microsecond=0)
    co = ci + timedelta(hours=2)

    # 1. Exact Multi-Room Tiered Pricing (2 hrs min): Room 1 (2 guests = ₹499*2) + Room 2 (3 guests = ₹699*2) = ₹2,396
    calc = client.post(
        f"/api/v1/short-term-stays/{stay['id']}/calculate-price",
        json={
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": co.isoformat(),
            "guests_count": 5,
            "rooms_allocation": [2, 3],
        },
    )
    assert calc.status_code == 200, calc.text
    assert calc.json()["base_amount_inr"] == 2396.0
    assert len(calc.json()["room_breakdown"]) == 2

    # 2. Invalid room (>3 guests) rejected with 400
    bad_calc = client.post(
        f"/api/v1/short-term-stays/{stay['id']}/calculate-price",
        json={
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": co.isoformat(),
            "guests_count": 4,
            "rooms_allocation": [4],
        },
    )
    assert bad_calc.status_code == 400

    # 3. Pay at Property booking: payment_status remains 'unpaid', host contact HIDDEN before confirmation
    bk = client.post(
        "/api/v1/short-term-stays/booking-requests",
        headers=buyer_h,
        json={
            "stay_id": stay["id"],
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": co.isoformat(),
            "guests_count": 5,
            "rooms_allocation": [2, 3],
            "payment_method": "pay_at_property",
            "guest_name": "Multi Room Guest",
            "guest_phone": "+919900223311",
        },
    )
    assert bk.status_code == 201, bk.text
    b_data = bk.json()["booking"]
    assert b_data["base_amount_inr"] == 2396.0
    assert b_data["payment_status"] == "unpaid"
    assert b_data["host_contact_unlocked"] is False
    assert b_data["host_phone"] is None

    # 4. Admin confirms booking -> host contact UNLOCKED!
    conf = client.patch(
        f"/api/v1/admin/short-term-stays/bookings/{b_data['id']}/status",
        headers=admin_h,
        json={"action": "confirm"},
    )
    assert conf.status_code == 200
    assert conf.json()["host_contact_unlocked"] is True
    assert conf.json()["host_phone"] is not None
