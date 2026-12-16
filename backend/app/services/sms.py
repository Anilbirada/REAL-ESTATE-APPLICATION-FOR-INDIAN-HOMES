"""Configurable SMS provider integration for Mobile OTP delivery.
Never logs OTP values. When SMS_PROVIDER_URL is configured, dispatches via HTTP POST.
In non-production environments without an SMS gateway, returns dev preview flags without claiming live SMS delivery.
"""
from typing import Tuple
import httpx
from app.core.config import settings


def is_sms_provider_configured() -> bool:
    return bool(settings.SMS_PROVIDER_URL and settings.SMS_PROVIDER_URL.strip())


def send_sms_otp(phone: str, otp_code: str, purpose: str = "password_reset") -> Tuple[bool, str]:
    """Dispatch an OTP message to `phone`. Returns (delivered, mode_label)."""
    if not is_sms_provider_configured():
        return False, "unconfigured"

    payload = {
        "to": phone,
        "sender": settings.SMS_SENDER_ID,
        "message": f"Your INDIAN HOMES PROPERTIES verification OTP is {otp_code}. Valid for 10 minutes. Do not share it.",
        "purpose": purpose,
    }
    headers = {"Content-Type": "application/json"}
    if settings.SMS_API_KEY:
        headers["Authorization"] = f"Bearer {settings.SMS_API_KEY}"

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(settings.SMS_PROVIDER_URL, json=payload, headers=headers)
            resp.raise_for_status()
        return True, "sms_gateway"
    except Exception:
        return False, "gateway_error"
