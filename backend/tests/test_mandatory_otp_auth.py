"""Tests enforcing mandatory SMS OTP verification and blocking unconfigured providers."""

from unittest.mock import patch
from app.core.config import settings
from app.sms.providers.mock import MockSmsProvider


def test_unconfigured_sms_provider_blocked_cleanly(client):
    with patch.object(settings, "SMS_PROVIDER", ""):
        res = client.post(
            "/api/v1/otp/send",
            json={
                "purpose": "register",
                "mobile": "9845088776",
                "full_name": "No Provider User",
                "terms_accepted": True,
            },
        )
        assert res.status_code == 503
        assert res.json()["code"] == "SMS_NOT_CONFIGURED"


def test_production_blocks_demo_accounts_on_otp_login(client):
    with patch.object(settings, "APP_ENV", "production"), patch.object(settings, "SMS_PROVIDER", "msg91"):
        res = client.post(
            "/api/v1/otp/send",
            json={"purpose": "login", "mobile": "9800000041", "country_code": "+91"},
        )
        assert res.status_code == 403
        assert res.json()["code"] == "ACCOUNT_SUSPENDED"


def test_registration_requires_valid_indian_mobile(client):
    bad = client.post(
        "/api/v1/otp/send",
        json={
            "purpose": "register",
            "mobile": "1234567890",
            "country_code": "+91",
            "full_name": "Bad Mobile",
            "terms_accepted": True,
        },
    )
    assert bad.status_code == 400
    assert bad.json()["code"] == "INVALID_MOBILE"
