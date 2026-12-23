"""
Automated Tests for Section 11 (5 Realistic NRI Test Datasets) & Section 12 (NRI Demo Mode).
Verifies:
- All 5 exact datasets (Rahul Kumar/London, Priya Sharma/Dubai, Arjun Rao/USA, Neha Patil/Singapore, Sanjay Kulkarni/Australia)
- Connected owner, property, tenant, agreement, rent, maintenance, inspection & timeline records
- Idempotency (re-seeding never duplicates)
- Mandatory non-legal / non-payment / non-sent safety watermarks
- Demo WhatsApp never invokes external API
- RBAC enforcement (regular buyer gets 403)
- Safe cleanup removes ONLY the 5 test datasets.
"""
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


def _user_hdr(db, *, email: str, full_name: str, phone: str, role_name: str) -> dict:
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
            password_hash="otp_test_hash",
            role_id=role.id,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return {"Authorization": f"Bearer {create_access_token(user.id, role.name)}"}


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_five_nri_datasets_demo_mode_and_safety(client, db_session):
    admin_hdr = _user_hdr(db_session, email="nri.demo.admin@example.com", full_name="NRI Demo Admin", phone="+919822220001", role_name="admin")
    buyer_hdr = _user_hdr(db_session, email="nri.demo.buyer@example.com", full_name="Ordinary Buyer", phone="+919822220002", role_name="buyer")

    # RBAC: Ordinary buyer cannot access NRI Demo Mode
    assert client.get("/api/v1/nri-demo/overview", headers=buyer_hdr).status_code == 403
    assert client.post("/api/v1/nri-demo/seed", headers=buyer_hdr).status_code == 403

    # 1. Seed 5 realistic NRI datasets
    s1 = client.post("/api/v1/nri-demo/seed", headers=admin_hdr)
    assert s1.status_code == 200, s1.text
    body = s1.json()
    assert body["count"] == 5
    by_code = {d["case_code"]: d for d in body["datasets"]}

    # Verify all 5 exact personas & scenarios
    assert by_code["IHP-TEST-NRI-001"]["owner_name"] == "Rahul Kumar"
    assert by_code["IHP-TEST-NRI-001"]["country"] == "United Kingdom"
    assert by_code["IHP-TEST-NRI-001"]["locality"] == "Whitefield"
    assert by_code["IHP-TEST-NRI-001"]["expected_rent_inr"] == 25000
    assert by_code["IHP-TEST-NRI-001"]["tenant_name"] == "Amit Sharma"
    assert by_code["IHP-TEST-NRI-001"]["agreement_number"] == "IHP-RA-DEMO-0001"

    assert by_code["IHP-TEST-NRI-002"]["owner_name"] == "Priya Sharma"
    assert by_code["IHP-TEST-NRI-002"]["country"] == "United Arab Emirates"
    assert by_code["IHP-TEST-NRI-002"]["locality"] == "Sarjapur Road"
    assert by_code["IHP-TEST-NRI-002"]["rent_record_id"] is not None

    assert by_code["IHP-TEST-NRI-003"]["owner_name"] == "Arjun Rao"
    assert by_code["IHP-TEST-NRI-003"]["country"] == "United States"
    assert by_code["IHP-TEST-NRI-003"]["maintenance_id"] is not None

    assert by_code["IHP-TEST-NRI-004"]["owner_name"] == "Neha Patil"
    assert by_code["IHP-TEST-NRI-004"]["country"] == "Singapore"
    assert by_code["IHP-TEST-NRI-004"]["tenant_owner_approval"] == "pending"

    assert by_code["IHP-TEST-NRI-005"]["owner_name"] == "Sanjay Kulkarni"
    assert by_code["IHP-TEST-NRI-005"]["country"] == "Australia"
    assert by_code["IHP-TEST-NRI-005"]["inspection_id"] is not None

    # 2. Idempotency: re-seeding returns same 5 case IDs (no duplicates)
    s2 = client.post("/api/v1/nri-demo/seed", headers=admin_hdr)
    assert s2.status_code == 200
    assert [d["case_id"] for d in s2.json()["datasets"]] == [d["case_id"] for d in body["datasets"]]

    # 3. Overview returns all 5 datasets with connected records & mandatory safety banners
    ov = client.get("/api/v1/nri-demo/overview", headers=admin_hdr)
    assert ov.status_code == 200, ov.text
    assert ov.json()["seeded_count"] == 5
    assert ov.json()["safety_banners"]["signature"] == "DEMO SIGNATURE – NOT LEGALLY VALID"
    assert ov.json()["safety_banners"]["payment"] == "DEMO TRANSACTION – NOT A REAL PAYMENT"
    assert ov.json()["safety_banners"]["notification"] == "DEMO NOTIFICATION – NOT SENT"

    # 4. Simulated actions return mandatory safety watermarks & never send real WhatsApp
    sig_sim = client.post("/api/v1/nri-demo/simulate", headers=admin_hdr, json={"case_code": "IHP-TEST-NRI-001", "action": "simulate_signature"})
    assert sig_sim.status_code == 200
    assert sig_sim.json()["watermark"] == "DEMO SIGNATURE – NOT LEGALLY VALID"

    pay_sim = client.post("/api/v1/nri-demo/simulate", headers=admin_hdr, json={"case_code": "IHP-TEST-NRI-002", "action": "simulate_payment"})
    assert pay_sim.status_code == 200
    assert pay_sim.json()["watermark"] == "DEMO TRANSACTION – NOT A REAL PAYMENT"

    wa_sim = client.post("/api/v1/nri-demo/simulate", headers=admin_hdr, json={"case_code": "IHP-TEST-NRI-001", "action": "simulate_whatsapp"})
    assert wa_sim.status_code == 200
    assert wa_sim.json()["watermark"] == "DEMO NOTIFICATION – NOT SENT"

    # Demo agreement WhatsApp endpoint must NEVER dispatch real Meta API call
    ag1_id = by_code["IHP-TEST-NRI-001"]["agreement_id"]
    wa_real = client.post(
        f"/api/v1/admin/rental-agreements/{ag1_id}/send-whatsapp",
        headers=admin_hdr,
        json={"signer_role": "owner", "base_url": "https://indian-homes.vercel.app"},
    )
    assert wa_real.status_code == 200
    assert wa_real.json()["sent_via_api"] is False

    # 5. Safe clear deletes ONLY the 5 test datasets
    clr = client.delete("/api/v1/nri-demo/clear", headers=admin_hdr)
    assert clr.status_code == 200
    assert clr.json()["deleted"]["cases"] == 5
