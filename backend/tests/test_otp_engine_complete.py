"""Comprehensive automated tests for RSR Technologies OTP-Only Authentication System."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.core.deps import _rate_buckets, ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME, CSRF_COOKIE_NAME
from app.core.security import normalize_phone
from app.db.session import SessionLocal
from app.main import app
from app.models.auth_otp import AuthenticationAuditLog, OtpChallenge, SmsDeliveryLog
from app.models.users import Role, User, UserSession
from app.sms.base_provider import SmsSendResult
from app.sms.providers.mock import MockSmsProvider
from app.sms.providers.msg91 import Msg91Provider
from app.sms.providers.twofactor import TwoFactorProvider


def _fresh_client() -> TestClient:
    _rate_buckets.clear()
    MockSmsProvider.reset()
    return TestClient(app)


def _clear_challenges(mobile: str) -> None:
    norm = normalize_phone(mobile, "+91")
    with SessionLocal() as db:
        for row in db.scalars(select(OtpChallenge).where(OtpChallenge.normalized_mobile == norm)).all():
            row.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=120)
            row.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()


def test_new_customer_registration_and_no_pre_verify_account():
    with _fresh_client() as client:
        mobile = "9123456001"
        norm = "+919123456001"
        send = client.post(
            "/api/v1/otp/send",
            json={
                "purpose": "register",
                "mobile": mobile,
                "country_code": "+91",
                "full_name": "Kiran Deshpande",
                "email": "kiran.otp@example.com",
                "role": "buyer",
                "terms_accepted": True,
            },
        )
        assert send.status_code == 200, send.text
        data = send.json()
        assert data["purpose"] == "register"
        assert data["masked_mobile"] == "+91 ******6001"
        assert "otp" not in send.text.lower() or "otp sent" in send.text.lower()

        # Account MUST NOT exist before OTP verification
        with SessionLocal() as db:
            assert db.scalar(select(User).where(User.normalized_mobile == norm)) is None
            chal = db.scalar(select(OtpChallenge).where(OtpChallenge.request_id == data["request_id"]))
            assert chal is not None
            otp = MockSmsProvider.last_otp_for(norm)
            assert otp is not None and len(otp) == 6
            # Plaintext OTP must NEVER be stored in DB
            assert chal.otp_hash != otp
            assert otp not in chal.otp_hash

        ver = client.post("/api/v1/otp/verify", json={"request_id": data["request_id"], "otp": otp})
        assert ver.status_code == 200, ver.text
        vbody = ver.json()
        assert vbody["authenticated"] is True
        assert vbody["is_new_user"] is True
        assert vbody["user"]["role"] == "buyer"
        assert vbody["user"]["mobile_verified"] is True
        assert vbody["user"]["phone"] == norm
        assert vbody["user"]["email"] == "kiran.otp@example.com"

        # Cookies set: HttpOnly access + refresh, readable CSRF
        assert ACCESS_COOKIE_NAME in ver.cookies
        assert REFRESH_COOKIE_NAME in ver.cookies
        assert CSRF_COOKIE_NAME in ver.cookies

        # Session restoration via cookies works
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["user"]["id"] == vbody["user"]["id"]


def test_duplicate_mobile_blocked_and_existing_user_login_preserves_id():
    with _fresh_client() as client:
        mobile = "9123456002"
        norm = "+919123456002"
        s1 = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Meera Joshi", "terms_accepted": True},
        )
        assert s1.status_code == 200
        v1 = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s1.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
        )
        assert v1.status_code == 200
        original_id = v1.json()["user"]["id"]

        # Duplicate registration rejected
        dup = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Another Person", "terms_accepted": True},
        )
        assert dup.status_code == 409
        assert dup.json()["code"] == "ACCOUNT_EXISTS"

        # Existing user login preserves exact account ID
        _clear_challenges(mobile)
        s2 = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": mobile})
        assert s2.status_code == 200
        v2 = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s2.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
        )
        assert v2.status_code == 200
        assert v2.json()["is_new_user"] is False
        assert v2.json()["user"]["id"] == original_id


def test_unregistered_mobile_login_returns_404():
    with _fresh_client() as client:
        res = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9999900099"})
        assert res.status_code == 404
        assert res.json()["code"] == "ACCOUNT_NOT_FOUND"


def test_invalid_otp_max_attempts_expired_and_replay():
    with _fresh_client() as client:
        mobile = "9123456003"
        norm = "+919123456003"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Attempt Tester", "terms_accepted": True},
        )
        assert s.status_code == 200
        req_id = s.json()["request_id"]
        real_otp = MockSmsProvider.last_otp_for(norm)
        wrong_otp = "000000" if real_otp != "000000" else "999999"

        # 4 wrong attempts -> 400 with attempts_remaining
        for i in range(4):
            bad = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": wrong_otp})
            assert bad.status_code == 400
            assert bad.json()["code"] == "INVALID_OTP"
            assert bad.json()["attempts_remaining"] == 4 - i

        # 5th wrong attempt -> 429 MAX_ATTEMPTS_EXCEEDED
        locked = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": wrong_otp})
        assert locked.status_code == 429
        assert locked.json()["code"] == "MAX_ATTEMPTS_EXCEEDED"

        # Even correct OTP is now rejected
        still_locked = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": real_otp})
        assert still_locked.status_code == 429

        # Expired OTP
        _clear_challenges(mobile)
        s2 = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Attempt Tester", "terms_accepted": True},
        )
        req_id2 = s2.json()["request_id"]
        otp2 = MockSmsProvider.last_otp_for(norm)
        with SessionLocal() as db:
            chal = db.scalar(select(OtpChallenge).where(OtpChallenge.request_id == req_id2))
            chal.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            db.commit()
        exp = client.post("/api/v1/otp/verify", json={"request_id": req_id2, "otp": otp2})
        assert exp.status_code == 400
        assert exp.json()["code"] == "OTP_EXPIRED"

        # Replay prevention
        _clear_challenges(mobile)
        s3 = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Attempt Tester", "terms_accepted": True},
        )
        req_id3 = s3.json()["request_id"]
        otp3 = MockSmsProvider.last_otp_for(norm)
        ok = client.post("/api/v1/otp/verify", json={"request_id": req_id3, "otp": otp3})
        assert ok.status_code == 200
        replay = client.post("/api/v1/otp/verify", json={"request_id": req_id3, "otp": otp3})
        assert replay.status_code == 400
        assert replay.json()["code"] == "OTP_ALREADY_USED"


def test_resend_cooldown_and_resend_success():
    with _fresh_client() as client:
        mobile = "9123456004"
        norm = "+919123456004"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Resend User", "terms_accepted": True},
        )
        assert s.status_code == 200
        req_id = s.json()["request_id"]
        first_otp = MockSmsProvider.last_otp_for(norm)

        # Immediate resend -> 429 cooldown
        too_soon = client.post("/api/v1/otp/resend", json={"request_id": req_id})
        assert too_soon.status_code == 429
        assert too_soon.json()["code"] == "RESEND_COOLDOWN"

        # Advance last_sent_at past 60s -> resend succeeds with fresh OTP
        with SessionLocal() as db:
            chal = db.scalar(select(OtpChallenge).where(OtpChallenge.request_id == req_id))
            chal.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=65)
            db.commit()

        resent = client.post("/api/v1/otp/resend", json={"request_id": req_id})
        assert resent.status_code == 200
        new_otp = MockSmsProvider.last_otp_for(norm)
        assert new_otp and len(new_otp) == 6
        ver = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": new_otp})
        assert ver.status_code == 200


def test_concurrent_otp_verification_allows_only_one():
    with _fresh_client() as client:
        mobile = "9123456005"
        norm = "+919123456005"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Race Tester", "terms_accepted": True},
        )
        assert s.status_code == 200
        req_id = s.json()["request_id"]
        otp = MockSmsProvider.last_otp_for(norm)

        def _attempt():
            with TestClient(app) as c:
                return c.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": otp}).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_attempt)
            f2 = pool.submit(_attempt)
            statuses = sorted([f1.result(), f2.result()])

        assert statuses == [200, 400]


def test_session_refresh_rotation_reuse_detection_and_logout_revocation():
    with _fresh_client() as client:
        mobile = "9123456006"
        norm = "+919123456006"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "Session User", "terms_accepted": True},
        )
        v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
        )
        assert v.status_code == 200
        access1 = v.json()["access_token"]
        refresh1 = v.json()["refresh_token"]

        # Refresh rotates token
        r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert r1.status_code == 200
        refresh2 = r1.json()["refresh_token"]
        assert refresh2 != refresh1

        # Simulate grace window expiry and replay old refresh1 -> revokes session!
        with SessionLocal() as db:
            sess = db.scalars(select(UserSession).order_by(UserSession.id.desc())).first()
            sess.rotated_at = datetime.now(timezone.utc) - timedelta(seconds=120)
            db.commit()

        reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert reuse.status_code == 401
        assert reuse.json()["code"] == "SESSION_REVOKED"

        # Old access token is immediately rejected because its session is revoked!
        me_after = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access1}"})
        assert me_after.status_code == 401

        # Fresh login + explicit logout immediately revokes access token
        _clear_challenges(mobile)
        s2 = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": mobile})
        v2 = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s2.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
        )
        access2 = v2.json()["access_token"]
        csrf = v2.cookies.get(CSRF_COOKIE_NAME)
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access2}"}).status_code == 200
        out = client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access2}", "X-CSRF-Token": csrf or ""},
        )
        assert out.status_code == 200
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access2}"}).status_code == 401


def test_csrf_required_for_cookie_authenticated_writes():
    with _fresh_client() as client:
        mobile = "9123456007"
        norm = "+919123456007"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile, "full_name": "CSRF Tester", "terms_accepted": True},
        )
        v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s.json()["request_id"], "otp": MockSmsProvider.last_otp_for(norm)},
        )
        assert v.status_code == 200
        csrf = v.cookies.get(CSRF_COOKIE_NAME)

        # Missing X-CSRF-Token with cookie auth -> 403
        no_csrf = client.put("/api/v1/auth/me", json={"full_name": "Updated Name"})
        assert no_csrf.status_code == 403

        # With valid X-CSRF-Token -> 200
        with_csrf = client.put(
            "/api/v1/auth/me",
            json={"full_name": "Updated Name"},
            headers={"X-CSRF-Token": csrf},
        )
        assert with_csrf.status_code == 200
        assert with_csrf.json()["user"]["full_name"] == "Updated Name"


def test_mobile_change_requires_otp_and_rejects_direct_put():
    with _fresh_client() as client:
        mobile1 = "9123456008"
        mobile2 = "9123456009"
        s = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": mobile1, "full_name": "Mobile Changer", "terms_accepted": True},
        )
        v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": s.json()["request_id"], "otp": MockSmsProvider.last_otp_for("+91" + mobile1)},
        )
        hdrs = {"Authorization": f"Bearer {v.json()['access_token']}"}

        # Direct phone change via PUT /auth/me rejected
        bad = client.put("/api/v1/auth/me", json={"phone": mobile2}, headers=hdrs)
        assert bad.status_code == 400

        # OTP-verified change_mobile flow succeeds
        cs = client.post(
            "/api/v1/otp/send",
            json={"purpose": "change_mobile", "mobile": mobile2},
            headers=hdrs,
        )
        assert cs.status_code == 200, cs.text
        cv = client.post(
            "/api/v1/otp/verify",
            json={"request_id": cs.json()["request_id"], "otp": MockSmsProvider.last_otp_for("+91" + mobile2)},
            headers=hdrs,
        )
        assert cv.status_code == 200, cv.text
        assert cv.json()["user"]["phone"] == "+91" + mobile2


def test_role_based_auth_admin_superadmin_and_escalation_guards():
    with _fresh_client() as client:
        # Public registration cannot create admin or super_admin
        bad_role = client.post(
            "/api/v1/otp/send",
            json={
                "purpose": "register",
                "mobile": "9123456010",
                "full_name": "Hacker",
                "role": "super_admin",
                "terms_accepted": True,
            },
        )
        assert bad_role.status_code == 400

        # Super Admin OTP login (seeded +91-9800000001)
        _clear_challenges("9800000001")
        sa_s = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9800000001"})
        assert sa_s.status_code == 200
        sa_v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": sa_s.json()["request_id"], "otp": MockSmsProvider.last_otp_for("+919800000001")},
        )
        assert sa_v.status_code == 200
        assert sa_v.json()["user"]["role"] == "super_admin"
        sa_id = sa_v.json()["user"]["id"]
        sa_hdrs = {"Authorization": f"Bearer {sa_v.json()['access_token']}"}

        # Admin OTP login (seeded +91-9800000002)
        _clear_challenges("9800000002")
        ad_s = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9800000002"})
        assert ad_s.status_code == 200
        ad_v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": ad_s.json()["request_id"], "otp": MockSmsProvider.last_otp_for("+919800000002")},
        )
        assert ad_v.status_code == 200
        assert ad_v.json()["user"]["role"] == "admin"
        ad_id = ad_v.json()["user"]["id"]
        ad_hdrs = {"Authorization": f"Bearer {ad_v.json()['access_token']}"}

        # Admin cannot modify Super Admin
        assert client.put(f"/api/v1/admin/users/{sa_id}", json={"is_suspended": True}, headers=ad_hdrs).status_code == 403
        # Admin cannot change own role
        assert client.put(f"/api/v1/admin/users/{ad_id}", json={"role": "super_admin"}, headers=ad_hdrs).status_code == 403
        # Super Admin cannot demote last Super Admin
        assert client.put(f"/api/v1/admin/users/{sa_id}", json={"role": "admin"}, headers=sa_hdrs).status_code == 403
        # Super Admin can access super_admin-only settings endpoint; Admin cannot
        assert client.put("/api/v1/admin/settings/site_mode", json={"value": "live"}, headers=ad_hdrs).status_code == 403
        assert client.put("/api/v1/admin/settings/site_mode", json={"value": "live"}, headers=sa_hdrs).status_code == 200


def test_legacy_password_endpoints_return_410_gone():
    with _fresh_client() as client:
        for path in (
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/forgot-password/send-otp",
            "/api/v1/auth/password-reset/request",
        ):
            r = client.post(path, json={})
            assert r.status_code == 410, f"{path} returned {r.status_code}"
            assert r.json()["code"] == "PASSWORD_AUTH_DISABLED"


def test_sms_provider_failures_timeouts_and_webhooks():
    with _fresh_client() as client:
        # 1. Timeout -> 504 SMS_TIMEOUT
        MockSmsProvider.forced_result = SmsSendResult(
            success=False, provider="msg91", status="timeout", error_code="SMS_TIMEOUT", error_message="Timed out"
        )
        t_res = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": "9123456011", "full_name": "Timeout User", "terms_accepted": True},
        )
        assert t_res.status_code == 504
        assert t_res.json()["code"] == "SMS_TIMEOUT"

        # 2. Provider failure -> 502 SMS_DELIVERY_FAILED
        MockSmsProvider.forced_result = SmsSendResult(
            success=False, provider="2factor", status="failed", error_code="SMS_HTTP_ERROR", error_message="500"
        )
        f_res = client.post(
            "/api/v1/otp/send",
            json={"purpose": "register", "mobile": "9123456012", "full_name": "Fail User", "terms_accepted": True},
        )
        assert f_res.status_code == 502
        assert f_res.json()["code"] == "SMS_DELIVERY_FAILED"
        MockSmsProvider.reset()

        # 3. MSG91 & 2Factor adapter unit tests (mocked httpx)
        with (
            patch.object(settings, "SMS_AUTH_KEY", "test-msg91-key"),
            patch.object(settings, "SMS_TEMPLATE_ID", "tpl-12345"),
            patch.object(settings, "SMS_SENDER_ID", "INDHOM"),
        ):
            fake_resp = httpx.Response(200, json={"type": "success", "request_id": "msg91-req-999"})
            with patch("httpx.Client.post", return_value=fake_resp):
                res = Msg91Provider().send_otp(normalized_mobile="+919123456013", otp_code="654321", purpose="login")
                assert res.success is True
                assert res.provider_request_id == "msg91-req-999"

            with patch("httpx.Client.post", side_effect=httpx.TimeoutException("timeout")):
                res_to = Msg91Provider().send_otp(normalized_mobile="+919123456013", otp_code="654321", purpose="login")
                assert res_to.success is False
                assert res_to.status == "timeout"

        with patch.object(settings, "SMS_API_KEY", "test-2f-key"):
            fake_2f = httpx.Response(200, json={"Status": "Success", "Details": "2f-sess-777"})
            with patch("httpx.Client.get", return_value=fake_2f):
                res2 = TwoFactorProvider().send_otp(normalized_mobile="+919123456014", otp_code="112233", purpose="login")
                assert res2.success is True
                assert res2.provider_request_id == "2f-sess-777"

        # 4. Delivery webhook updates sms_delivery_logs
        with SessionLocal() as db:
            db.add(
                SmsDeliveryLog(
                    provider="msg91",
                    normalized_mobile="+919123456013",
                    purpose="login",
                    provider_request_id="msg91-dlr-001",
                    status="sent",
                )
            )
            db.commit()

        wh_unauth = client.post("/api/v1/sms/webhooks/msg91", json={"request_id": "msg91-dlr-001", "status": "delivered"})
        assert wh_unauth.status_code == 401

        wh_ok = client.post(
            "/api/v1/sms/webhooks/msg91",
            headers={"X-Webhook-Secret": "test-webhook-secret"},
            json={"request_id": "msg91-dlr-001", "status": "delivered"},
        )
        assert wh_ok.status_code == 200
        assert wh_ok.json()["processed"] == 1
        with SessionLocal() as db:
            row = db.scalar(select(SmsDeliveryLog).where(SmsDeliveryLog.provider_request_id == "msg91-dlr-001"))
            assert row.status == "delivered"
            assert row.delivered_at is not None


def test_legacy_unverified_account_and_admin_recovery():
    with _fresh_client() as client:
        # Create a legacy user without verified mobile
        with SessionLocal() as db:
            buyer_role = db.scalar(select(Role).where(Role.name == "buyer"))
            legacy = User(
                email="legacy.unverified@example.com",
                normalized_email="legacy.unverified@example.com",
                full_name="Legacy User",
                phone="+919123456015",
                normalized_mobile="+919123456015",
                password_hash=None,
                role_id=buyer_role.id,
                is_active=True,
                is_verified=False,
                mobile_verified=False,
            )
            db.add(legacy)
            db.commit()
            legacy_id = legacy.id

        # Login blocked with ACCOUNT_RECOVERY_REQUIRED
        blocked = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9123456015"})
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "ACCOUNT_RECOVERY_REQUIRED"

        # Admin binds verified mobile with audit reason
        _clear_challenges("9800000002")
        ad_s = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9800000002"})
        ad_v = client.post(
            "/api/v1/otp/verify",
            json={"request_id": ad_s.json()["request_id"], "otp": MockSmsProvider.last_otp_for("+919800000002")},
        )
        ad_hdrs = {"Authorization": f"Bearer {ad_v.json()['access_token']}"}

        rec = client.post(
            f"/api/v1/admin/users/{legacy_id}/mobile",
            json={"mobile": "9123456016", "country_code": "+91", "reason": "Verified customer KYC via support ticket #441"},
            headers=ad_hdrs,
        )
        assert rec.status_code == 200, rec.text
        assert rec.json()["mobile_login_ready"] is True

        # Now the recovered user can log in via OTP!
        s = client.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9123456016"})
        assert s.status_code == 200


def test_database_failure_returns_500_without_crashing():
    with _fresh_client() as client:
        with patch("app.api.v1.otp._find_user_by_mobile", side_effect=OperationalError("stmt", {}, Exception("db down"))):
            with TestClient(app, raise_server_exceptions=False) as c:
                r = c.post("/api/v1/otp/send", json={"purpose": "login", "mobile": "9123456017"})
                assert r.status_code == 500


def test_temporary_password_mode_switch_register_and_login():
    with _fresh_client() as client:
        # Default mode is otp
        assert client.get("/api/v1/auth/mode").json()["auth_mode"] == "otp"

        with patch.object(settings, "AUTH_MODE", "password"):
            assert client.get("/api/v1/auth/mode").json()["auth_mode"] == "password"
            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "full_name": "Free Mode User",
                    "mobile": "9123456099",
                    "country_code": "+91",
                    "password": "StrongPass@2026",
                    "confirm_password": "StrongPass@2026",
                    "role": "owner",
                    "terms_accepted": True,
                },
            )
            assert reg.status_code == 200, reg.text
            assert reg.json()["authenticated"] is True
            assert reg.json()["user"]["phone"] == "+919123456099"
            assert ACCESS_COOKIE_NAME in reg.cookies

            # Wrong password -> 401
            bad = client.post(
                "/api/v1/auth/login",
                json={"mobile": "9123456099", "country_code": "+91", "password": "WrongPassword@1"},
            )
            assert bad.status_code == 401

            # Correct password -> 200
            ok = client.post(
                "/api/v1/auth/login",
                json={"mobile": "9123456099", "country_code": "+91", "password": "StrongPass@2026"},
            )
            assert ok.status_code == 200, ok.text
            assert ok.json()["user"]["phone"] == "+919123456099"
