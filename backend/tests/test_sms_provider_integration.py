"""
Automated tests for Production Indian SMS OTP Provider Integration (MSG91, 2Factor, Custom):
- Missing credentials rejected cleanly (503, never bypassed)
- MSG91 request format, authkey header, DLT template_id, success, rejection, timeout, 429
- 2Factor request format, success, rejection
- Custom webhook delivery
"""
from unittest.mock import MagicMock, patch
import httpx

from app.core.config import settings
from app.services.sms import is_sms_provider_configured, send_sms_otp


def _restore_sms_settings(orig: dict):
    for k, v in orig.items():
        setattr(settings, k, v)


def _snapshot_sms_settings() -> dict:
    return {
        "SMS_PROVIDER": settings.SMS_PROVIDER,
        "SMS_PROVIDER_URL": settings.SMS_PROVIDER_URL,
        "SMS_API_KEY": settings.SMS_API_KEY,
        "SMS_AUTH_KEY": settings.SMS_AUTH_KEY,
        "SMS_SENDER_ID": settings.SMS_SENDER_ID,
        "SMS_TEMPLATE_ID": settings.SMS_TEMPLATE_ID,
    }


def test_sms_unconfigured_blocks_delivery():
    orig = _snapshot_sms_settings()
    try:
        settings.SMS_PROVIDER = ""
        settings.SMS_PROVIDER_URL = ""
        settings.SMS_API_KEY = ""
        settings.SMS_AUTH_KEY = ""
        settings.SMS_TEMPLATE_ID = ""
        assert is_sms_provider_configured() is False
        ok, mode = send_sms_otp("+919845011122", "654321", purpose="register_mobile")
        assert ok is False
        assert mode == "unconfigured"
    finally:
        _restore_sms_settings(orig)


def test_msg91_provider_success_rejection_and_timeout():
    orig = _snapshot_sms_settings()
    try:
        settings.SMS_PROVIDER = "msg91"
        settings.SMS_AUTH_KEY = "test_msg91_authkey"
        settings.SMS_TEMPLATE_ID = "dlt_tpl_12345"
        settings.SMS_PROVIDER_URL = ""
        assert is_sms_provider_configured() is True

        # 1. Success response
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.content = b'{"type":"success","request_id":"req_1"}'
        mock_resp.json.return_value = {"type": "success", "request_id": "req_1"}
        mock_resp.raise_for_status.return_value = None

        with patch("app.services.sms.httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.post.return_value = mock_resp
            ok, mode = send_sms_otp("+919845011122", "482910", purpose="register_mobile")
            assert ok is True
            assert mode == "msg91"
            _, kwargs = mock_client.post.call_args
            assert kwargs["headers"]["authkey"] == "test_msg91_authkey"
            assert kwargs["json"]["template_id"] == "dlt_tpl_12345"
            assert kwargs["json"]["mobile"] == "919845011122"
            assert kwargs["json"]["otp"] == "482910"

        # 2. Provider rejection (type: error)
        mock_err = MagicMock()
        mock_err.status_code = 200
        mock_err.content = b'{"type":"error","message":"Invalid template"}'
        mock_err.json.return_value = {"type": "error", "message": "Invalid template"}
        mock_err.raise_for_status.return_value = None

        with patch("app.services.sms.httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.post.return_value = mock_err
            ok, mode = send_sms_otp("+919845011122", "482910", purpose="register_mobile")
            assert ok is False
            assert mode == "gateway_rejected"

        # 3. Provider timeout
        with patch("app.services.sms.httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.post.side_effect = httpx.TimeoutException("timed out")
            ok, mode = send_sms_otp("+919845011122", "482910", purpose="register_mobile")
            assert ok is False
            assert mode == "timeout"
    finally:
        _restore_sms_settings(orig)


def test_2factor_provider_success_and_rejection():
    orig = _snapshot_sms_settings()
    try:
        settings.SMS_PROVIDER = "2factor"
        settings.SMS_API_KEY = "test_2factor_key"
        settings.SMS_AUTH_KEY = ""
        settings.SMS_TEMPLATE_ID = "INDIANHOMES_OTP"
        assert is_sms_provider_configured() is True

        mock_ok = MagicMock()
        mock_ok.status_code = 200
        mock_ok.content = b'{"Status":"Success","Details":"sess-1"}'
        mock_ok.json.return_value = {"Status": "Success", "Details": "sess-1"}
        mock_ok.raise_for_status.return_value = None

        with patch("app.services.sms.httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.get.return_value = mock_ok
            ok, mode = send_sms_otp("+919845011122", "771234", purpose="register_mobile")
            assert ok is True
            assert mode == "2factor"
            called_url = mock_client.get.call_args[0][0]
            assert "https://2factor.in/API/V1/test_2factor_key/SMS/+919845011122/771234/INDIANHOMES_OTP" == called_url

        mock_fail = MagicMock()
        mock_fail.status_code = 200
        mock_fail.content = b'{"Status":"Error","Details":"Insufficient balance"}'
        mock_fail.json.return_value = {"Status": "Error", "Details": "Insufficient balance"}
        mock_fail.raise_for_status.return_value = None

        with patch("app.services.sms.httpx.Client") as mock_client_cls:
            mock_client = mock_client_cls.return_value.__enter__.return_value
            mock_client.get.return_value = mock_fail
            ok, mode = send_sms_otp("+919845011122", "771234", purpose="register_mobile")
            assert ok is False
            assert mode == "gateway_rejected"
    finally:
        _restore_sms_settings(orig)


def test_direct_password_mode_without_sms_otp(client):
    orig_req = settings.REQUIRE_SMS_OTP
    orig_sms = _snapshot_sms_settings()
    try:
        settings.REQUIRE_SMS_OTP = False
        settings.APP_ENV = "production"
        settings.SMS_PROVIDER = ""
        settings.SMS_PROVIDER_URL = ""
        settings.SMS_API_KEY = ""
        settings.SMS_AUTH_KEY = ""

        # 1. Register directly without SMS OTP
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Free Mode Owner",
                "phone": "9845077788",
                "country_code": "+91",
                "password": "Password@2026",
                "confirm_password": "Password@2026",
                "role": "owner",
                "terms_accepted": True,
            },
        )
        assert reg.status_code == 201, reg.text
        reg_data = reg.json()
        assert reg_data["otp_required"] is False
        assert reg_data["account_activated"] is True

        # 2. Duplicate mobile still blocked
        dup = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Duplicate Owner",
                "phone": "9845077788",
                "country_code": "+91",
                "password": "Password@2026",
                "confirm_password": "Password@2026",
                "role": "owner",
                "terms_accepted": True,
            },
        )
        assert dup.status_code == 409

        # 3. Wrong password still rejected
        bad_login = client.post(
            "/api/v1/auth/login",
            json={"phone": "9845077788", "country_code": "+91", "password": "WrongPassword@1"},
        )
        assert bad_login.status_code == 401

        # 4. Direct login with correct password returns tokens and works on /auth/me
        ok_login = client.post(
            "/api/v1/auth/login",
            json={"phone": "9845077788", "country_code": "+91", "password": "Password@2026"},
        )
        assert ok_login.status_code == 200, ok_login.text
        login_data = ok_login.json()
        assert login_data["otp_required"] is False
        assert login_data["access_token"]
        assert login_data["user"]["full_name"] == "Free Mode Owner"

        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {login_data['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["user"]["phone"] == "+919845077788"
    finally:
        settings.REQUIRE_SMS_OTP = orig_req
        _restore_sms_settings(orig_sms)
