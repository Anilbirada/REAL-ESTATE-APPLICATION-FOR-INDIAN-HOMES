from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.marketplace import RecoveryOTP
from app.models.users import User
from app.models.system import AuditLog


def test_otp_only_new_user_and_existing_user_no_duplicates(client):
    captured: list[str] = []
    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (captured.append(c) or True, "2factor")),
    ):
        # 1. Send OTP for a brand-new Indian mobile number
        s1 = client.post(
            "/api/v1/auth/otp-login/send",
            json={"phone": "9845061122", "country_code": "+91"},
        )
        assert s1.status_code == 200, s1.text
        d1 = s1.json()
        assert d1["sent"] is True
        assert d1["is_existing_user"] is False
        assert d1["cooldown_seconds"] == 60
        assert d1["expires_in_seconds"] == 300
        # Never expose OTP in API response
        assert captured[-1] not in s1.text

        # Verify OTP hash stored (not plaintext) and audit log contains no OTP
        with SessionLocal() as db:
            rec = db.scalar(
                select(RecoveryOTP)
                .where(RecoveryOTP.target == "+919845061122", RecoveryOTP.purpose == "mobile_otp_auth")
                .order_by(RecoveryOTP.created_at.desc())
            )
            assert rec is not None
            assert captured[-1] not in rec.otp_hash
            logs = db.scalars(select(AuditLog).where(AuditLog.action == "user.otp_auth_sent")).all()
            assert all(captured[-1] not in (l.details or "") for l in logs)

        # 2. Attempting to self-register as admin or super_admin must be blocked without burning OTP
        admin_attempt = client.post(
            "/api/v1/auth/otp-login/verify",
            json={
                "phone": "9845061122",
                "country_code": "+91",
                "otp_code": captured[-1],
                "full_name": "Evil Admin",
                "role": "super_admin",
                "terms_accepted": True,
            },
        )
        assert admin_attempt.status_code == 400

        # 3. Valid new-user verify creates account & returns tokens
        v1 = client.post(
            "/api/v1/auth/otp-login/verify",
            json={
                "phone": "9845061122",
                "country_code": "+91",
                "otp_code": captured[-1],
                "full_name": "Priya Nair",
                "role": "owner",
                "terms_accepted": True,
            },
        )
        assert v1.status_code == 200, v1.text
        t1 = v1.json()
        assert t1["access_token"]
        assert t1["refresh_token"]
        assert t1["user"]["full_name"] == "Priya Nair"
        assert t1["user"]["role"] == "owner"
        created_user_id = t1["user"]["id"]

        # 4. OTP replay must fail
        replay = client.post(
            "/api/v1/auth/otp-login/verify",
            json={"phone": "9845061122", "country_code": "+91", "otp_code": captured[-1]},
        )
        assert replay.status_code == 400

        # 5. Cooldown enforced within 60 seconds
        too_soon = client.post(
            "/api/v1/auth/otp-login/send",
            json={"phone": "9845061122", "country_code": "+91"},
        )
        assert too_soon.status_code == 429

        # 6. Simulate cooldown elapsed -> send OTP again for existing user
        with SessionLocal() as db:
            old_recs = db.scalars(select(RecoveryOTP).where(RecoveryOTP.target == "+919845061122")).all()
            for r in old_recs:
                r.created_at = datetime.now(timezone.utc) - timedelta(seconds=120)
            db.commit()

        s2 = client.post(
            "/api/v1/auth/otp-login/send",
            json={"phone": "9845061122", "country_code": "+91"},
        )
        assert s2.status_code == 200, s2.text
        assert s2.json()["is_existing_user"] is True

        v2 = client.post(
            "/api/v1/auth/otp-login/verify",
            json={"phone": "9845061122", "country_code": "+91", "otp_code": captured[-1]},
        )
        assert v2.status_code == 200, v2.text
        t2 = v2.json()
        # Same user ID preserved, zero duplicates
        assert t2["user"]["id"] == created_user_id
        with SessionLocal() as db:
            cnt = len(db.scalars(select(User).where(User.phone == "+919845061122")).all())
            assert cnt == 1

        # 7. Token refresh rotates tokens, and logout revokes refresh token
        ref = client.post("/api/v1/auth/refresh", json={"refresh_token": t2["refresh_token"]})
        assert ref.status_code == 200, ref.text
        ref_data = ref.json()
        assert ref_data["access_token"]

        lo = client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": ref_data["refresh_token"]},
            headers={"Authorization": f"Bearer {ref_data['access_token']}"},
        )
        assert lo.status_code == 200

        ref_after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": ref_data["refresh_token"]})
        assert ref_after_logout.status_code == 401


def test_otp_only_expired_and_bruteforce_lockout(client):
    captured: list[str] = []
    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (captured.append(c) or True, "msg91")),
    ):
        # 1. Expired OTP rejected
        s1 = client.post("/api/v1/auth/otp-login/send", json={"phone": "9845063344", "country_code": "+91"})
        assert s1.status_code == 200
        with SessionLocal() as db:
            rec = db.scalar(
                select(RecoveryOTP)
                .where(RecoveryOTP.target == "+919845063344", RecoveryOTP.purpose == "mobile_otp_auth")
                .order_by(RecoveryOTP.created_at.desc())
            )
            rec.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            db.commit()

        exp_res = client.post(
            "/api/v1/auth/otp-login/verify",
            json={
                "phone": "9845063344",
                "country_code": "+91",
                "otp_code": captured[-1],
                "full_name": "Expired Tester",
                "role": "buyer",
                "terms_accepted": True,
            },
        )
        assert exp_res.status_code == 400
        assert "expired" in exp_res.json()["detail"].lower()

        # 2. Brute-force 5 wrong OTP attempts trigger 429 lockout
        s2 = client.post("/api/v1/auth/otp-login/send", json={"phone": "9845065566", "country_code": "+91"})
        assert s2.status_code == 200
        wrong_code = "000000" if captured[-1] != "000000" else "999999"
        statuses = []
        for _ in range(5):
            r = client.post(
                "/api/v1/auth/otp-login/verify",
                json={
                    "phone": "9845065566",
                    "country_code": "+91",
                    "otp_code": wrong_code,
                    "full_name": "Brute Tester",
                    "role": "buyer",
                    "terms_accepted": True,
                },
            )
            statuses.append(r.status_code)
        assert statuses[:4] == [400, 400, 400, 400]
        assert statuses[4] == 429

        # Locked out from requesting new OTP too
        locked_send = client.post("/api/v1/auth/otp-login/send", json={"phone": "9845065566", "country_code": "+91"})
        assert locked_send.status_code == 429
