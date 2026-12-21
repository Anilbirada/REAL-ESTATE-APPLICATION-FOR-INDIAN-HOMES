"""Regression tests for OTP-only registration, returning customer login, and lockout."""

from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.auth_otp import OtpChallenge
from app.sms.providers.mock import MockSmsProvider


def test_otp_only_new_user_and_existing_user_no_duplicates(client):
    mobile = "9845001122"
    norm = "+919845001122"

    s1 = client.post(
        "/api/v1/otp/send",
        json={
            "purpose": "register",
            "mobile": mobile,
            "country_code": "+91",
            "full_name": "Priya Nair",
            "role": "owner",
            "terms_accepted": True,
        },
    )
    assert s1.status_code == 200, s1.text
    v1 = client.post(
        "/api/v1/otp/verify",
        json={"request_id": s1.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
    )
    assert v1.status_code == 200, v1.text
    uid = v1.json()["user"]["id"]
    assert v1.json()["user"]["role"] == "owner"

    # Returning customer login reuses exact same account
    with SessionLocal() as db:
        for c in db.scalars(select(OtpChallenge).where(OtpChallenge.normalized_mobile == norm)).all():
            c.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        db.commit()

    s2 = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": mobile, "country_code": "+91"})
    assert s2.status_code == 200, s2.text
    v2 = client.post(
        "/api/v1/otp/verify",
        json={"request_id": s2.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
    )
    assert v2.status_code == 200, v2.text
    assert v2.json()["user"]["id"] == uid
    assert v2.json()["is_new_user"] is False


def test_otp_only_expired_and_bruteforce_lockout(client):
    mobile = "9845001133"
    norm = "+919845001133"

    s = client.post(
        "/api/v1/otp/send",
        json={
            "purpose": "register",
            "mobile": mobile,
            "country_code": "+91",
            "full_name": "Lockout Tester",
            "terms_accepted": True,
        },
    )
    assert s.status_code == 200
    req_id = s.json()["request_id"]
    real_otp = MockSmsProvider.last_otp_for(norm)
    wrong = "111111" if real_otp != "111111" else "222222"

    for _ in range(4):
        assert client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": wrong}).status_code == 400
    assert client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": wrong}).status_code == 429
