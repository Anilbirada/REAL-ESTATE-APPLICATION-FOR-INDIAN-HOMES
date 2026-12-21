"""Comprehensive automated tests for Mandatory OTP Verification (Registration, Login, Recovery, Security)."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.marketplace import RecoveryOTP
from app.models.users import User, PendingRegistration


def _register_and_activate(client, *, email: str, phone: str, full_name: str, password: str = "StrongPass@2026", role: str = "buyer"):
    email_otps: list[str] = []
    sms_otps: list[str] = []

    def _cap_email(to_email: str, otp_code: str, purpose: str = "register_email"):
        email_otps.append(otp_code)
        return True, "smtp"

    def _cap_sms(to_phone: str, otp_code: str, purpose: str = "register_mobile"):
        sms_otps.append(otp_code)
        return True, "sms_gateway"

    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_email_otp", side_effect=_cap_email),
        patch("app.api.v1.auth.send_sms_otp", side_effect=_cap_sms),
    ):
        init = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": full_name,
                "phone": phone,
                "country_code": "+91",
                "password": password,
                "confirm_password": password,
                "role": role,
                "terms_accepted": True,
            },
        )
        assert init.status_code == 201, init.text
        init_data = init.json()
        assert "access_token" not in init_data
        assert "dev_otp_preview" not in init_data
        reg_token = init_data["registration_token"]

        v_email = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": email_otps[-1]},
        )
        assert v_email.status_code == 200, v_email.text
        assert v_email.json()["account_activated"] is False

        v_mobile = client.post(
            "/api/v1/auth/register/verify-mobile",
            json={"registration_token": reg_token, "otp_code": sms_otps[-1]},
        )
        assert v_mobile.status_code == 200, v_mobile.text
        assert v_mobile.json()["account_activated"] is True
        assert "Congratulations!" in v_mobile.json()["message"]
        return init_data


def test_registration_mandatory_dual_otp_and_duplicate_blocking(client):
    # 1. Incomplete registration must NOT create an active User record
    email_otps: list[str] = []
    sms_otps: list[str] = []
    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_email_otp", side_effect=lambda t, c, purpose="": (email_otps.append(c) or True, "smtp")),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (sms_otps.append(c) or True, "sms_gateway")),
    ):
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": "incomplete.user@example.com",
                "full_name": "Incomplete User",
                "phone": "9876500001",
                "password": "Password@2026",
                "confirm_password": "Password@2026",
                "role": "buyer",
                "terms_accepted": True,
            },
        )
        assert res.status_code == 201
        reg_token = res.json()["registration_token"]

        # Verify DB has PendingRegistration, NOT User
        with SessionLocal() as db:
            assert db.scalar(select(User).where(User.normalized_email == "incomplete.user@example.com")) is None
            assert db.scalar(select(PendingRegistration).where(PendingRegistration.registration_token == reg_token)) is not None

        # Cross-purpose OTP check: mobile OTP must fail on email endpoint
        cross = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": sms_otps[-1]},
        )
        assert cross.status_code == 400

        # Incorrect email OTP
        bad_email = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": "000000"},
        )
        assert bad_email.status_code == 400

        # Verify email OTP
        ok_email = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": email_otps[-1]},
        )
        assert ok_email.status_code == 200
        assert ok_email.json()["account_activated"] is False

        # Attempt OTP reuse
        reuse_email = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": email_otps[-1]},
        )
        assert reuse_email.status_code == 200  # already verified, still waiting for mobile

        # Verify mobile OTP -> activates account
        ok_mobile = client.post(
            "/api/v1/auth/register/verify-mobile",
            json={"registration_token": reg_token, "otp_code": sms_otps[-1]},
        )
        assert ok_mobile.status_code == 200
        assert ok_mobile.json()["account_activated"] is True

    # 2. Confirm User is active & verified in DB
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.normalized_email == "incomplete.user@example.com"))
        assert u is not None
        assert u.email_verified is True
        assert u.mobile_verified is True
        assert u.account_status == "active"

    # 3. Duplicate email & duplicate mobile must be blocked (409)
    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
    ):
        dup_email = client.post(
            "/api/v1/auth/register",
            json={
                "email": "incomplete.user@example.com",
                "full_name": "Dup Email",
                "phone": "9876500099",
                "password": "Password@2026",
                "terms_accepted": True,
            },
        )
        assert dup_email.status_code == 409
        assert "already exists" in dup_email.json()["detail"].lower()

        dup_mobile = client.post(
            "/api/v1/auth/register",
            json={
                "email": "brandnew.email@example.com",
                "full_name": "Dup Mobile",
                "phone": "+91 9876500001",
                "password": "Password@2026",
                "terms_accepted": True,
            },
        )
        assert dup_mobile.status_code == 409
        assert "already exists" in dup_mobile.json()["detail"].lower()


def test_login_mandatory_otp_session_protection_and_bruteforce(client):
    _register_and_activate(
        client,
        email="otp.login.user@example.com",
        phone="9876500011",
        full_name="OTP Login User",
        password="LoginPass@2026",
        role="buyer",
    )

    sms_otps: list[str] = []
    email_otps: list[str] = []
    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (sms_otps.append(c) or True, "sms_gateway")),
        patch("app.api.v1.auth.send_email_otp", side_effect=lambda t, c, purpose="": (email_otps.append(c) or True, "smtp")),
    ):
        # 1. Password login must return challenge, NO access_token
        li = client.post(
            "/api/v1/auth/login",
            json={"phone": "9876500011", "country_code": "+91", "password": "LoginPass@2026"},
        )
        assert li.status_code == 200, li.text
        challenge = li.json()
        assert challenge["otp_required"] is True
        assert "access_token" not in challenge
        assert "dev_otp_preview" not in challenge

        # 2. Protected routes must reject unauthenticated requests before OTP verification
        assert client.get("/api/v1/auth/me").status_code == 401
        assert client.get("/api/v1/wishlist").status_code == 401

        # 3. Verify login OTP -> grants tokens
        ver = client.post(
            "/api/v1/auth/login/verify-otp",
            json={"challenge_token": challenge["challenge_token"], "otp_code": sms_otps[-1], "channel": "sms"},
        )
        assert ver.status_code == 200, ver.text
        tokens = ver.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # 4. Replay of same OTP must fail
        replay = client.post(
            "/api/v1/auth/login/verify-otp",
            json={"challenge_token": challenge["challenge_token"], "otp_code": sms_otps[-1], "channel": "sms"},
        )
        assert replay.status_code == 400

        # 5. Dashboard (/auth/me) accessible, Admin route forbidden (403)
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
        assert client.get("/api/v1/admin/dashboard", headers=headers).status_code == 403

        # 6. Logout and login again -> immediate login hits 60s OTP cooldown, after cooldown fresh OTP is required
        lo = client.post("/api/v1/auth/logout", headers=headers, json={"refresh_token": tokens["refresh_token"]})
        assert lo.status_code == 200

        immediate_li2 = client.post(
            "/api/v1/auth/login",
            json={"email": "otp.login.user@example.com", "password": "LoginPass@2026"},
        )
        assert immediate_li2.status_code == 429

        # Simulate 61s elapsed so fresh login OTP can be issued
        with SessionLocal() as db:
            prev_otp = db.scalar(
                select(RecoveryOTP)
                .where(RecoveryOTP.purpose == "login_otp")
                .order_by(RecoveryOTP.id.desc())
            )
            prev_otp.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
            db.commit()

        li2 = client.post(
            "/api/v1/auth/login",
            json={"email": "otp.login.user@example.com", "password": "LoginPass@2026"},
        )
        assert li2.status_code == 200
        ch2 = li2.json()["challenge_token"]

        # Switch to Email OTP channel (resend cooldown applies per channel)
        sw = client.post("/api/v1/auth/login/resend-otp", json={"challenge_token": ch2, "channel": "email"})
        assert sw.status_code == 200

        # Brute-force protection: 5 wrong OTP attempts lock the channel (429)
        for _ in range(4):
            bad = client.post(
                "/api/v1/auth/login/verify-otp",
                json={"challenge_token": ch2, "otp_code": "999999", "channel": "email"},
            )
            assert bad.status_code == 400
        locked = client.post(
            "/api/v1/auth/login/verify-otp",
            json={"challenge_token": ch2, "otp_code": "999999", "channel": "email"},
        )
        assert locked.status_code == 429
        assert "too many attempts" in locked.json()["detail"].lower()


def test_expired_otp_rejected_and_unconfigured_provider_blocked(client):
    # Unconfigured provider must fail with 503 (never fake delivery)
    orig_env = settings.APP_ENV
    try:
        settings.APP_ENV = "production"
        with patch("app.api.v1.auth.is_email_provider_configured", return_value=False):
            unconf = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "unconf.test@example.com",
                    "full_name": "Unconf User",
                    "phone": "9876500022",
                    "password": "Password@2026",
                    "terms_accepted": True,
                },
            )
            assert unconf.status_code == 503
    finally:
        settings.APP_ENV = orig_env

    # Expired OTP test
    email_otps: list[str] = []
    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_email_otp", side_effect=lambda t, c, purpose="": (email_otps.append(c) or True, "smtp")),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (True, "sms_gateway")),
    ):
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": "expired.otp@example.com",
                "full_name": "Expired OTP",
                "phone": "9876500033",
                "password": "Password@2026",
                "terms_accepted": True,
            },
        )
        assert res.status_code == 201
        reg_token = res.json()["registration_token"]

        with SessionLocal() as db:
            rec = db.scalar(
                select(RecoveryOTP)
                .where(RecoveryOTP.target == "expired.otp@example.com", RecoveryOTP.purpose == "register_email")
                .order_by(RecoveryOTP.id.desc())
            )
            rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()

        exp_resp = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": email_otps[-1]},
        )
        assert exp_resp.status_code == 400
        assert "expired" in exp_resp.json()["detail"].lower()
