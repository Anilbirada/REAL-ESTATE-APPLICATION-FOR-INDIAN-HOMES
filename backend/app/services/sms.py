"""Backwards-compatible facade delegating to the provider-agnostic app.sms package."""

from typing import Tuple

from app.sms.provider_factory import get_sms_provider, is_sms_provider_configured

__all__ = ["is_sms_provider_configured", "send_sms_otp"]


def send_sms_otp(phone: str, otp_code: str, purpose: str = "login") -> Tuple[bool, str]:
    """Dispatch an OTP message via the active SMS provider. Returns (delivered, mode_label)."""
    provider = get_sms_provider()
    if not provider or not provider.is_configured():
        return False, "unconfigured"
    result = provider.send_otp(
        normalized_mobile=phone,
        otp_code=otp_code,
        purpose=purpose,
    )
    if result.success:
        return True, result.provider
    return False, result.status
