"""Provider-agnostic SMS OTP integration layer for Indian Homes Properties (RSR Technologies)."""

from app.sms.base_provider import (
    BaseSmsProvider,
    SmsDeliveryCallback,
    SmsSendResult,
    SmsConfigurationError,
)
from app.sms.provider_factory import get_sms_provider, is_sms_provider_configured, get_sms_provider_status
from app.sms.sms_service import SmsService

__all__ = [
    "BaseSmsProvider",
    "SmsDeliveryCallback",
    "SmsSendResult",
    "SmsConfigurationError",
    "get_sms_provider",
    "is_sms_provider_configured",
    "get_sms_provider_status",
    "SmsService",
]
