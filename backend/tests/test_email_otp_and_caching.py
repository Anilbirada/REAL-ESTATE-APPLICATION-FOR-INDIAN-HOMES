"""Automated tests for Email/Gmail OTP verification lifecycle and ETag/304 image caching."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.auth_otp import OtpChallenge
from app.models.properties import Property, PropertyImage
from app.models.users import Role, User


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _make_user(db_session, *, full_name: str, phone: str, role_name: str = "buyer"):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    u = User(
        full_name=full_name,
        phone=phone,
        normalized_mobile=phone,
        role_id=role.id,
        is_active=True,
        is_verified=True,
        mobile_verified=True,
        email_verified=False,
        account_status="active",
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = create_access_token(u.id, role_name)
    return u, {"Authorization": f"Bearer {token}"}


def test_email_otp_full_lifecycle_security_and_db_verification(client, db_session):
    user, headers = _make_user(db_session, full_name="Email Test User", phone="+919845772201")
    target_email = "emailtest.blr@example.com"

    # 1. Without SMTP configured, returns honest 503 (never fakes delivery)
    with patch("app.api.v1.otp.is_email_provider_configured", return_value=False):
        r_unconf = client.post(
            "/api/v1/otp/email/send",
            headers=headers,
            json={"email": target_email, "purpose": "verify_contact_email"},
        )
        assert r_unconf.status_code == 503
        assert r_unconf.json()["code"] == "EMAIL_PROVIDER_NOT_CONFIGURED"

    # 2. Invalid email rejected
    r_bad = client.post(
        "/api/v1/otp/email/send",
        headers=headers,
        json={"email": "not-an-email", "purpose": "verify_contact_email"},
    )
    assert r_bad.status_code == 400
    assert r_bad.json()["code"] == "INVALID_EMAIL"

    # 3. With SMTP delivery mocked, captures OTP sent, enforces 60s resend cooldown, rejects wrong OTP, accepts valid OTP, rejects reuse
    sent_codes: list[str] = []

    def _fake_send(to_email: str, otp_code: str, purpose: str = "verify_contact_email"):
        sent_codes.append(otp_code)
        return True, "smtp"

    with patch("app.api.v1.otp.is_email_provider_configured", return_value=True), patch(
        "app.api.v1.otp.send_email_otp", side_effect=_fake_send
    ):
        r_send = client.post(
            "/api/v1/otp/email/send",
            headers=headers,
            json={"email": target_email, "purpose": "verify_contact_email"},
        )
        assert r_send.status_code == 200
        req_id = r_send.json()["request_id"]
        assert len(sent_codes) == 1
        real_otp = sent_codes[0]
        assert len(real_otp) == 6 and real_otp.isdigit()

        # Cooldown enforced
        r_cool = client.post(
            "/api/v1/otp/email/send",
            headers=headers,
            json={"email": target_email, "purpose": "verify_contact_email"},
        )
        assert r_cool.status_code == 429
        assert r_cool.json()["code"] == "OTP_RESEND_COOLDOWN"

    # Wrong OTP rejected
    wrong_otp = "000000" if real_otp != "000000" else "999999"
    r_wrong = client.post(
        "/api/v1/otp/email/verify",
        headers=headers,
        json={"request_id": req_id, "otp": wrong_otp},
    )
    assert r_wrong.status_code == 400
    assert r_wrong.json()["code"] == "OTP_INVALID"
    assert r_wrong.json()["attempts_remaining"] == 4

    # Valid OTP succeeds and marks user.email_verified = True in DB
    r_ok = client.post(
        "/api/v1/otp/email/verify",
        headers=headers,
        json={"request_id": req_id, "otp": real_otp},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["verified"] is True
    assert r_ok.json()["email_verified"] is True

    db_session.expire_all()
    refreshed = db_session.get(User, user.id)
    assert refreshed.email_verified is True
    assert refreshed.normalized_email == target_email

    # Single-use: replaying verified OTP is rejected
    r_replay = client.post(
        "/api/v1/otp/email/verify",
        headers=headers,
        json={"request_id": req_id, "otp": real_otp},
    )
    assert r_replay.status_code == 400
    assert r_replay.json()["code"] == "OTP_ALREADY_USED"


def test_email_otp_expired_rejected(client, db_session):
    user, headers = _make_user(db_session, full_name="Expiry User", phone="+919845772202")
    sent_codes: list[str] = []

    def _fake_send(to_email: str, otp_code: str, purpose: str = "verify_contact_email"):
        sent_codes.append(otp_code)
        return True, "smtp"

    with patch("app.api.v1.otp.is_email_provider_configured", return_value=True), patch(
        "app.api.v1.otp.send_email_otp", side_effect=_fake_send
    ):
        r_send = client.post(
            "/api/v1/otp/email/send",
            headers=headers,
            json={"email": "expired.blr@example.com", "purpose": "verify_contact_email"},
        )
        assert r_send.status_code == 200
        req_id = r_send.json()["request_id"]

    ch = db_session.scalar(select(OtpChallenge).where(OtpChallenge.request_id == req_id))
    ch.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.commit()

    r_exp = client.post(
        "/api/v1/otp/email/verify",
        headers=headers,
        json={"request_id": req_id, "otp": sent_codes[0]},
    )
    assert r_exp.status_code == 400
    assert r_exp.json()["code"] == "OTP_EXPIRED"


def test_property_image_etag_and_304_cache_validation(client, db_session):
    prop = db_session.scalar(select(Property).limit(1))
    assert prop is not None
    filename = "test_etag_cache_img.png"
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    img = PropertyImage(
        property_id=prop.id,
        image_url=f"/uploads/properties/{filename}",
        mime_type="image/png",
        image_data=png_bytes,
    )
    db_session.add(img)
    db_session.commit()

    r1 = client.get(f"/uploads/properties/{filename}")
    assert r1.status_code == 200
    assert "immutable" in r1.headers.get("cache-control", "")
    etag = r1.headers.get("etag")
    assert etag

    r2 = client.get(f"/uploads/properties/{filename}", headers={"If-None-Match": etag})
    assert r2.status_code == 304
