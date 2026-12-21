from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.locations import Region, Location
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


def test_short_term_stay_search_pricing_conflict_and_payment_e2e(client, db_session):
    # 1. Public discovery returns seeded Bengaluru stays
    res = client.get("/api/v1/short-term-stays")
    assert res.status_code == 200
    stays = res.json()["items"]
    assert len(stays) >= 6
    assert all(s["city_name"] == "Bengaluru" for s in stays)

    # 2. Owner creates a 1-unit stay in Bengaluru (rejects non-Bengaluru)
    owner, owner_headers = _make_user(db_session, full_name="Stay Host BLR", phone="+919845770001", role_name="owner")
    reg = db_session.scalar(select(Region).where(Region.slug == "east"))
    loc = db_session.scalar(select(Location).where(Location.region_id == reg.id, Location.is_active.is_(True)))

    bad = client.post(
        "/api/v1/short-term-stays/owner/stays",
        headers=owner_headers,
        json={
            "title": "Invalid Mumbai Stay",
            "description": "Should be rejected because only Bengaluru is allowed.",
            "state_name": "Maharashtra",
            "city_name": "Mumbai",
            "locality": "Bandra",
            "address": "Bandra West, Mumbai",
            "hourly_rate_inr": 500,
            "daily_rate_inr": 3000,
        },
    )
    assert bad.status_code == 400

    created_stay = client.post(
        "/api/v1/short-term-stays/owner/stays",
        headers=owner_headers,
        json={
            "title": "Whitefield Executive Hourly & Daily Suite",
            "description": "Quiet executive suite near ITPL with fiber Wi-Fi, AC, and 24x7 self check-in.",
            "stay_type": "studio",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": reg.id,
            "location_id": loc.id,
            "locality": loc.locality,
            "pincode": loc.pincode,
            "address": "EPIP Road, Whitefield, Bengaluru",
            "hourly_rate_inr": 400,
            "daily_rate_inr": 2800,
            "min_hours": 3,
            "cleaning_fee_inr": 200,
            "max_guests": 2,
            "rooms": [
                {
                    "room_name": "Single Unit Executive Room",
                    "room_type": "studio",
                    "max_guests": 2,
                    "hourly_rate_inr": 400,
                    "daily_rate_inr": 2800,
                    "total_units": 1,
                }
            ],
        },
    )
    assert created_stay.status_code == 201, created_stay.text
    stay = created_stay.json()
    room_id = stay["rooms"][0]["id"]

    # 3. Hourly & Daily pricing calculation
    ci = (datetime.now(timezone.utc) + timedelta(hours=5)).replace(minute=0, second=0, microsecond=0)
    co_4h = ci + timedelta(hours=4)
    p_hr = client.post(
        f"/api/v1/short-term-stays/{stay['id']}/calculate-price",
        json={"room_id": room_id, "booking_mode": "hourly", "check_in_at": ci.isoformat(), "check_out_at": co_4h.isoformat(), "guests_count": 2},
    )
    assert p_hr.status_code == 200
    assert p_hr.json()["duration_hours"] == 4
    assert p_hr.json()["base_amount_inr"] == 1600.0
    assert p_hr.json()["available"] is True

    co_2d = ci + timedelta(days=2)
    p_day = client.post(
        f"/api/v1/short-term-stays/{stay['id']}/calculate-price",
        json={"room_id": room_id, "booking_mode": "daily", "check_in_at": ci.isoformat(), "check_out_at": co_2d.isoformat(), "guests_count": 2},
    )
    assert p_day.status_code == 200
    assert p_day.json()["duration_days"] == 2
    assert p_day.json()["base_amount_inr"] == 5600.0

    # 4. Customer creates hourly booking + sandbox payment verification
    cust, cust_headers = _make_user(db_session, full_name="Guest Priya", phone="+919845770002", role_name="buyer")
    bk = client.post(
        "/api/v1/short-term-stays/bookings",
        headers=cust_headers,
        json={
            "stay_id": stay["id"],
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": co_4h.isoformat(),
            "guests_count": 2,
            "guest_name": "Guest Priya",
            "guest_phone": "+919845770002",
        },
    )
    assert bk.status_code == 201, bk.text
    booking_id = bk.json()["booking"]["id"]
    order_id = bk.json()["payment_order"]["razorpay_order_id"]

    # 5. BOOKING CONFLICT PROTECTION: Overlapping booking on the same 1-unit room MUST fail with 409
    conflict = client.post(
        "/api/v1/short-term-stays/bookings",
        headers=cust_headers,
        json={
            "stay_id": stay["id"],
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": (ci + timedelta(hours=1)).isoformat(),
            "check_out_at": (co_4h + timedelta(hours=1)).isoformat(),
            "guests_count": 1,
            "guest_name": "Second Guest",
            "guest_phone": "+919845770003",
        },
    )
    assert conflict.status_code == 409

    # 6. Verify payment -> booking confirmed
    ver = client.post(
        f"/api/v1/short-term-stays/bookings/{booking_id}/verify-payment",
        headers=cust_headers,
        json={"razorpay_order_id": order_id, "razorpay_payment_id": "pay_sandbox_test123"},
    )
    assert ver.status_code == 200
    assert ver.json()["confirmed"] is True
    assert ver.json()["booking"]["status"] == "confirmed"
    assert ver.json()["booking"]["payment_status"] == "paid"

    # 7. Customer sees booking in /my-bookings & owner sees it in /owner/stays
    my_b = client.get("/api/v1/short-term-stays/my-bookings", headers=cust_headers)
    assert my_b.status_code == 200
    assert any(b["id"] == booking_id for b in my_b.json())

    own_b = client.get("/api/v1/short-term-stays/owner/stays", headers=owner_headers)
    assert own_b.status_code == 200
    assert any(b["id"] == booking_id for b in own_b.json()["bookings"])

    # 8. Admin RBAC & moderation
    assert client.get("/api/v1/admin/short-term-stays", headers=cust_headers).status_code == 403
    admin, admin_headers = _make_user(db_session, full_name="Admin BLR", phone="+919845770009", role_name="admin")
    adm = client.get("/api/v1/admin/short-term-stays", headers=admin_headers)
    assert adm.status_code == 200
    assert adm.json()["stats"]["confirmed_bookings"] >= 1
    assert adm.json()["stats"]["total_revenue_inr"] >= 1600.0

    mod = client.post(
        f"/api/v1/admin/short-term-stays/{stay['id']}/moderate",
        headers=admin_headers,
        json={"action": "toggle_featured"},
    )
    assert mod.status_code == 200

    # 9. Webhook signature verification
    old_secret = settings.RAZORPAY_WEBHOOK_SECRET
    try:
        settings.RAZORPAY_WEBHOOK_SECRET = "test_webhook_secret_123"
        raw = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {"id": "pay_wh_1", "order_id": order_id, "amount": 100000}}}}).encode()
        bad_wh = client.post("/api/v1/short-term-stays/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": "invalid"})
        assert bad_wh.status_code == 400
        good_sig = hmac.new(b"test_webhook_secret_123", raw, hashlib.sha256).hexdigest()
        good_wh = client.post("/api/v1/short-term-stays/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": good_sig})
        assert good_wh.status_code == 200
    finally:
        settings.RAZORPAY_WEBHOOK_SECRET = old_secret
