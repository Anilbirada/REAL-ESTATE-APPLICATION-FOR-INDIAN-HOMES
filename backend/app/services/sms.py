"""Configurable SMS provider integration for Registration, Login, and Password Recovery Mobile OTP delivery.
Never logs OTP values. When SMS_PROVIDER_URL is configured, dispatches via HTTP POST.
Never reports delivery success if SMS gateway is unconfigured or rejects the request.
"""
from typing import Tuple
import httpx
from app.core.config import settings

SMS_PURPOSE_TEMPLATES = {
    "register_mobile": "Your INDIAN HOMES PROPERTIES registration OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "login_otp": "Your INDIAN HOMES PROPERTIES login OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "password_reset": "Your INDIAN HOMES PROPERTIES password reset OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "verify_contact_mobile": "Your INDIAN HOMES PROPERTIES mobile verification OTP is {otp}. Valid for 5 minutes.",
}


def is_sms_provider_configured() -> bool:
    return bool(settings.SMS_PROVIDER_URL and settings.SMS_PROVIDER_URL.strip())


def send_sms_otp(phone: str, otp_code: str, purpose: str = "password_reset") -> Tuple[bool, str]:
    """Dispatch an OTP message to `phone`. Returns (delivered, mode_label)."""
    if not is_sms_provider_configured():
        return False, "unconfigured"

    template = SMS_PURPOSE_TEMPLATES.get(purpose, SMS_PURPOSE_TEMPLATES["password_reset"])
    payload = {
        "to": phone,
        "sender": settings.SMS_SENDER_ID,
        "message": template.format(otp=otp_code),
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
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            return False, "rate_limited"
        return False, "gateway_error"
    except Exception:
        return False, "gateway_error"
