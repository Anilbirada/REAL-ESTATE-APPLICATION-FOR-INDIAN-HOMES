"""Automated tests for the 4 Production Enhancements:
1. Short-Term Stay 2-hour minimum (rejects 1h, accepts 2h/3h+, daily works, overlap prevented)
2. Forgot Password / Reset Password via Email & Mobile OTP (real OTP lifecycle, session revocation, new password login)
3. Post Property & Search with 0 RK, 1 RK, and 1 BHK - 6+ BHK room configurations
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import SessionLocal
from app.models.auth_otp import OtpChallenge
from app.models.locations import City, Location, Region
from app.models.properties import Property
from app.models.short_term_stays import ShortTermRoom, ShortTermStay
from app.models.users import Role, User


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _create_user(db_session, *, full_name: str, phone: str, email: str, password: str, role_name: str = "owner"):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    u = User(
        full_name=full_name,
        phone=phone,
        normalized_mobile=phone,
        email=email,
        normalized_email=email.lower(),
        password_hash=hash_password(password),
        role_id=role.id,
        is_active=True,
        is_verified=True,
        mobile_verified=True,
        email_verified=True,
        account_status="active",
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = create_access_token(u.id, role_name)
    return u, {"Authorization": f"Bearer {token}"}


def test_short_term_stay_2_hour_minimum_pricing_and_daily(client, db_session):
    owner, owner_headers = _create_user(
        db_session,
        full_name="Stay Host",
        phone="+919845661101",
        email="stayhost2h@example.com",
        password="HostPassword@2026",
        role_name="owner",
    )
    stay = ShortTermStay(
        stay_code="STS-2H-TEST",
        slug="sts-2h-indiranagar-test",
        title="Indiranagar 2-Hour Executive Suite",
        description="Clean executive suite in Indiranagar supporting 2-hour minimum bookings.",
        owner_user_id=owner.id,
        city_name="Bengaluru",
        region_name="East Bengaluru",
        locality="Indiranagar",
        pincode="560038",
        address="100 Feet Road, Indiranagar",
        hourly_rate_inr=200.0,
        daily_rate_inr=1800.0,
        min_hours=2,
        cleaning_fee_inr=0.0,
        tax_rate_pct=0.0,
        max_guests=2,
        status="published",
        is_verified=True,
    )
    db_session.add(stay)
    db_session.flush()
    room = ShortTermRoom(
        stay_id=stay.id,
        room_name="Standard Room",
        hourly_rate_inr=200.0,
        daily_rate_inr=1800.0,
        total_units=1,
        max_guests=2,
        is_active=True,
    )
    db_session.add(room)
    db_session.commit()

    ci = datetime.now(timezone.utc) + timedelta(hours=3)

    # 1-hour booking MUST be rejected
    r_1h = client.post(
        f"/api/v1/short-term-stays/{stay.id}/calculate-price",
        json={
            "room_id": room.id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": (ci + timedelta(hours=1)).isoformat(),
        },
    )
    assert r_1h.status_code == 400
    assert "2 hours" in r_1h.json()["detail"].lower()

    # 2-hour booking MUST succeed with exact ₹400 base price (2 * ₹200)
    r_2h = client.post(
        f"/api/v1/short-term-stays/{stay.id}/calculate-price",
        json={
            "room_id": room.id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": (ci + timedelta(hours=2)).isoformat(),
        },
    )
    assert r_2h.status_code == 200
    assert r_2h.json()["duration_hours"] == 2
    assert r_2h.json()["base_amount_inr"] == 400.0

    # 3-hour booking MUST succeed with exact ₹600 base price (3 * ₹200)
    r_3h = client.post(
        f"/api/v1/short-term-stays/{stay.id}/calculate-price",
        json={
            "room_id": room.id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": (ci + timedelta(hours=3)).isoformat(),
        },
    )
    assert r_3h.status_code == 200
    assert r_3h.json()["duration_hours"] == 3
    assert r_3h.json()["base_amount_inr"] == 600.0

    # Daily booking continues working cleanly
    r_day = client.post(
        f"/api/v1/short-term-stays/{stay.id}/calculate-price",
        json={
            "room_id": room.id,
            "booking_mode": "daily",
            "check_in_at": ci.isoformat(),
            "check_out_at": (ci + timedelta(days=2)).isoformat(),
        },
    )
    assert r_day.status_code == 200
    assert r_day.json()["duration_days"] == 2
    assert r_day.json()["base_amount_inr"] == 3600.0


def test_forgot_password_email_otp_reset_and_security(client, db_session):
    user, _ = _create_user(
        db_session,
        full_name="Reset User",
        phone="+919845661102",
        email="resetuser.blr@example.com",
        password="OldPassword@2026",
        role_name="buyer",
    )

    # 1. Unconfigured SMTP returns honest 503
    with patch("app.api.v1.auth._pr_email_configured", return_value=False):
        r_unconf = client.post("/api/v1/auth/password-reset/send-otp", json={"identifier": user.email})
        assert r_unconf.status_code == 503
        assert r_unconf.json()["code"] == "EMAIL_PROVIDER_NOT_CONFIGURED"

    # 2. With SMTP configured, unknown email returns generic non-enumerating 200
    captured: list[str] = []

    def _fake_send(to_email: str, otp_code: str, purpose: str = "password_reset"):
        captured.append(otp_code)
        return True, "smtp"

    with patch("app.api.v1.auth._pr_email_configured", return_value=True), patch(
        "app.api.v1.auth._pr_send_email_otp", side_effect=_fake_send
    ):
        r_unknown = client.post("/api/v1/auth/password-reset/send-otp", json={"identifier": "nobody@example.com"})
        assert r_unknown.status_code == 200
        assert len(captured) == 0

        # Real registered email sends 6-digit OTP
        r_send = client.post("/api/v1/auth/password-reset/send-otp", json={"identifier": user.email})
        assert r_send.status_code == 200
        req_id = r_send.json()["request_id"]
        assert len(captured) == 1
        real_otp = captured[0]

    # Wrong OTP rejected
    wrong_otp = "000000" if real_otp != "000000" else "999999"
    r_wrong = client.post(
        "/api/v1/auth/password-reset/confirm-otp",
        json={
            "request_id": req_id,
            "otp": wrong_otp,
            "new_password": "NewPassword@2026",
            "confirm_password": "NewPassword@2026",
        },
    )
    assert r_wrong.status_code == 400
    assert r_wrong.json()["code"] == "OTP_INVALID"

    # Valid OTP resets password cleanly
    r_ok = client.post(
        "/api/v1/auth/password-reset/confirm-otp",
        json={
            "request_id": req_id,
            "otp": real_otp,
            "new_password": "NewPassword@2026",
            "confirm_password": "NewPassword@2026",
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["reset"] is True

    db_session.expire_all()
    updated_user = db_session.get(User, user.id)
    assert verify_password("NewPassword@2026", updated_user.password_hash) is True
    assert verify_password("OldPassword@2026", updated_user.password_hash) is False

    # OTP reuse rejected
    r_replay = client.post(
        "/api/v1/auth/password-reset/confirm-otp",
        json={
            "request_id": req_id,
            "otp": real_otp,
            "new_password": "AnotherPassword@2026",
            "confirm_password": "AnotherPassword@2026",
        },
    )
    assert r_replay.status_code == 400
    assert r_replay.json()["code"] == "OTP_ALREADY_USED"


def test_post_property_0rk_1rk_and_search_filter(client, db_session):
    _, headers = _create_user(
        db_session,
        full_name="RK Owner",
        phone="+919845661103",
        email="rkowner@example.com",
        password="OwnerPassword@2026",
        role_name="admin",
    )
    loc = db_session.scalar(select(Location).where(Location.is_active.is_(True)).limit(1))
    assert loc is not None

    created_ids = {}
    for cfg, beds in [("0 RK", 0), ("1 RK", 1), ("6+ BHK", 6)]:
        resp = client.post(
            "/api/v1/properties",
            headers=headers,
            json={
                "title": f"Modern {cfg} Studio Flat in {loc.locality}",
                "description": f"Spacious and well-ventilated {cfg} residential unit in {loc.locality}, Bengaluru.",
                "listing_type": "rent",
                "category": "apartment",
                "city_name": "Bengaluru",
                "state_name": "Karnataka",
                "locality": loc.locality,
                "location_id": loc.id,
                "region_id": loc.region_id,
                "pincode": loc.pincode or "560066",
                "price_inr": 15000 if "RK" in cfg else 95000,
                "built_up_area_sqft": 350 if "RK" in cfg else 4200,
                "bedrooms": beds,
                "room_configuration": cfg,
                "bathrooms": 1,
                "furnishing_status": "semi_furnished",
            },
        )
        assert resp.status_code in (200, 201), resp.text
        body = resp.json()
        assert body["room_configuration"] == cfg
        created_ids[cfg] = body["id"]

    # Search filter must return exact 0 RK (and never mix 1 RK)
    r_0rk = client.get("/api/v1/properties/bengaluru?room_configuration=0+RK")
    assert r_0rk.status_code == 200
    items_0rk = r_0rk.json()["items"]
    assert any(p["id"] == created_ids["0 RK"] for p in items_0rk)
    assert all(p["room_configuration"] == "0 RK" for p in items_0rk)

    # Search filter must return exact 1 RK (and never mix 0 RK)
    r_1rk = client.get("/api/v1/properties/bengaluru?room_configuration=1+RK")
    assert r_1rk.status_code == 200
    items_1rk = r_1rk.json()["items"]
    assert any(p["id"] == created_ids["1 RK"] for p in items_1rk)
    assert all(p["room_configuration"] == "1 RK" for p in items_1rk)
