"""Tests for provider-agnostic SMS gateway integration (MSG91, 2Factor, factory, and prod guards)."""

from unittest.mock import patch
import httpx

from app.core.config import settings
from app.sms.provider_factory import get_sms_provider, is_sms_provider_configured
from app.sms.providers.mock import MockSmsProvider
from app.sms.providers.msg91 import Msg91Provider
from app.sms.providers.twofactor import TwoFactorProvider


def test_msg91_provider_success_rejection_and_timeout():
    with (
        patch.object(settings, "SMS_PROVIDER", "msg91"),
        patch.object(settings, "SMS_AUTH_KEY", "test-auth-key"),
        patch.object(settings, "SMS_TEMPLATE_ID", "tpl_indianhomes_otp"),
        patch.object(settings, "SMS_SENDER_ID", "INDHOM"),
        patch.object(settings, "SMS_ENTITY_ID", "110100000001"),
    ):
        provider = get_sms_provider()
        assert isinstance(provider, Msg91Provider)
        assert is_sms_provider_configured() is True

        ok_resp = httpx.Response(200, json={"type": "success", "request_id": "req-msg91-1"})
        with patch("httpx.Client.post", return_value=ok_resp):
            res = provider.send_otp(normalized_mobile="+919876543210", otp_code="123456", purpose="login")
            assert res.success is True
            assert res.provider == "msg91"
            assert res.provider_request_id == "req-msg91-1"

        err_resp = httpx.Response(200, json={"type": "error", "message": "Invalid authkey"})
        with patch("httpx.Client.post", return_value=err_resp):
            res = provider.send_otp(normalized_mobile="+919876543210", otp_code="123456", purpose="login")
            assert res.success is False
            assert res.status == "invalid_credentials"

        with patch("httpx.Client.post", side_effect=httpx.TimeoutException("timed out")):
            res = provider.send_otp(normalized_mobile="+919876543210", otp_code="123456", purpose="login")
            assert res.success is False
            assert res.status == "timeout"


def test_2factor_provider_success_and_rejection():
    with (
        patch.object(settings, "SMS_PROVIDER", "2factor"),
        patch.object(settings, "SMS_API_KEY", "2f-api-key-123"),
        patch.object(settings, "SMS_TEMPLATE_ID", "INDHOM_OTP"),
    ):
        provider = get_sms_provider()
        assert isinstance(provider, TwoFactorProvider)
        assert is_sms_provider_configured() is True

        ok_resp = httpx.Response(200, json={"Status": "Success", "Details": "sess-2f-001"})
        with patch("httpx.Client.get", return_value=ok_resp):
            res = provider.send_otp(normalized_mobile="+919876543210", otp_code="654321", purpose="register")
            assert res.success is True
            assert res.provider == "2factor"
            assert res.provider_request_id == "sess-2f-001"

        rej_resp = httpx.Response(200, json={"Status": "Error", "Details": "Invalid API Key"})
        with patch("httpx.Client.get", return_value=rej_resp):
            res = provider.send_otp(normalized_mobile="+919876543210", otp_code="654321", purpose="register")
            assert res.success is False
            assert res.status == "invalid_credentials"


def test_mock_provider_forbidden_in_production():
    with patch.object(settings, "APP_ENV", "production"), patch.object(settings, "SMS_PROVIDER", "mock"):
        assert get_sms_provider() is None
        assert is_sms_provider_configured() is False
        res = MockSmsProvider().send_otp(normalized_mobile="+919876543210", otp_code="123456", purpose="login")
        assert res.success is False
        assert res.error_code == "MOCK_FORBIDDEN"
