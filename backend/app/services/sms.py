"""Production SMS OTP gateway integration for Indian mobile numbers.

Supported providers (configured via backend environment variables only):
- MSG91 (SMS_PROVIDER="msg91"): Requires SMS_AUTH_KEY (or SMS_API_KEY) and SMS_TEMPLATE_ID (DLT-approved OTP template).
- 2Factor (SMS_PROVIDER="2factor"): Requires SMS_API_KEY (optional SMS_TEMPLATE_ID for custom DLT template name).
- Custom HTTP Webhook (SMS_PROVIDER="custom" or SMS_PROVIDER_URL set): Requires SMS_PROVIDER_URL (optional SMS_API_KEY).

Security rules:
- Never logs OTP values or API keys.
- Never reports delivery success if credentials are missing or the provider rejects/times out.
"""
import re
from typing import Tuple
from urllib.parse import quote

import httpx

from app.core.config import settings

SMS_PURPOSE_TEMPLATES = {
    "register_mobile": "Your INDIAN HOMES PROPERTIES registration OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "login_otp": "Your INDIAN HOMES PROPERTIES login OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "password_reset": "Your INDIAN HOMES PROPERTIES password reset OTP is {otp}. Valid for 5 minutes. Do not share it.",
    "verify_contact_mobile": "Your INDIAN HOMES PROPERTIES mobile verification OTP is {otp}. Valid for 5 minutes.",
}


def _active_sms_provider() -> str:
    explicit = (settings.SMS_PROVIDER or "").strip().lower()
    if explicit in {"msg91", "2factor", "custom"}:
        return explicit
    if settings.SMS_PROVIDER_URL and settings.SMS_PROVIDER_URL.strip():
        return "custom"
    return ""


def _sms_key() -> str:
    return (settings.SMS_AUTH_KEY or settings.SMS_API_KEY or "").strip()


def _digits_indian_mobile(phone: str) -> str:
    """Return '91XXXXXXXXXX' format expected by Indian gateways like MSG91."""
    digits = re.sub(r"\D+", "", phone or "")
    if len(digits) == 10 and digits[0] in "6789":
        return f"91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    return digits


def is_sms_provider_configured() -> bool:
    provider = _active_sms_provider()
    if provider == "msg91":
        return bool(_sms_key() and (settings.SMS_TEMPLATE_ID or "").strip())
    if provider == "2factor":
        return bool(_sms_key())
    if provider == "custom":
        return bool(settings.SMS_PROVIDER_URL and settings.SMS_PROVIDER_URL.strip())
    return False


def _send_via_msg91(phone: str, otp_code: str) -> Tuple[bool, str]:
    mobile = _digits_indian_mobile(phone)
    url = (settings.SMS_PROVIDER_URL or "https://control.msg91.com/api/v5/otp").strip()
    headers = {
        "Content-Type": "application/json",
        "authkey": _sms_key(),
    }
    payload = {
        "template_id": settings.SMS_TEMPLATE_ID.strip(),
        "mobile": mobile,
        "otp": otp_code,
        "otp_expiry": 5,
    }
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json=payload, headers=headers)
            if resp.status_code == 429:
                return False, "rate_limited"
            resp.raise_for_status()
            data = resp.json() if resp.content else {}
            if isinstance(data, dict) and str(data.get("type", "")).lower() == "error":
                return False, "gateway_rejected"
        return True, "msg91"
    except httpx.TimeoutException:
        return False, "timeout"
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            return False, "rate_limited"
        return False, "gateway_error"
    except Exception:
        return False, "gateway_error"


def _send_via_2factor(phone: str, otp_code: str) -> Tuple[bool, str]:
    api_key = quote(_sms_key(), safe="")
    mobile = quote(phone.strip(), safe="+")
    otp_seg = quote(otp_code.strip(), safe="")
    tpl = (settings.SMS_TEMPLATE_ID or "").strip()
    if tpl:
        url = f"https://2factor.in/API/V1/{api_key}/SMS/{mobile}/{otp_seg}/{quote(tpl, safe='')}"
    else:
        url = f"https://2factor.in/API/V1/{api_key}/SMS/{mobile}/{otp_seg}"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(url)
            if resp.status_code == 429:
                return False, "rate_limited"
            resp.raise_for_status()
            data = resp.json() if resp.content else {}
            if isinstance(data, dict) and str(data.get("Status", "")).lower() != "success":
                return False, "gateway_rejected"
        return True, "2factor"
    except httpx.TimeoutException:
        return False, "timeout"
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            return False, "rate_limited"
        return False, "gateway_error"
    except Exception:
        return False, "gateway_error"


def _send_via_custom(phone: str, otp_code: str, purpose: str) -> Tuple[bool, str]:
    template = SMS_PURPOSE_TEMPLATES.get(purpose, SMS_PURPOSE_TEMPLATES["password_reset"])
    payload = {
        "to": phone,
        "sender": settings.SMS_SENDER_ID,
        "message": template.format(otp=otp_code),
        "purpose": purpose,
    }
    headers = {"Content-Type": "application/json"}
    key = _sms_key()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(settings.SMS_PROVIDER_URL.strip(), json=payload, headers=headers)
            if resp.status_code == 429:
                return False, "rate_limited"
            resp.raise_for_status()
        return True, "sms_gateway"
    except httpx.TimeoutException:
        return False, "timeout"
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            return False, "rate_limited"
        return False, "gateway_error"
    except Exception:
        return False, "gateway_error"


def send_sms_otp(phone: str, otp_code: str, purpose: str = "password_reset") -> Tuple[bool, str]:
    """Dispatch an OTP message to `phone`. Returns (delivered, mode_label)."""
    if not is_sms_provider_configured():
        return False, "unconfigured"

    provider = _active_sms_provider()
    if provider == "msg91":
        return _send_via_msg91(phone, otp_code)
    if provider == "2factor":
        return _send_via_2factor(phone, otp_code)
    return _send_via_custom(phone, otp_code, purpose)
