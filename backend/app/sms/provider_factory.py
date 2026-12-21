"""SMS provider factory: selects provider strictly from backend configuration."""

from typing import Optional

from app.core.config import settings
from app.sms.base_provider import BaseSmsProvider
from app.sms.providers.msg91 import Msg91Provider
from app.sms.providers.twofactor import TwoFactorProvider
from app.sms.providers.mock import MockSmsProvider

SUPPORTED_PRODUCTION_PROVIDERS = ("msg91", "2factor")


def get_sms_provider(provider_name: Optional[str] = None) -> Optional[BaseSmsProvider]:
    """Instantiate the active SMS provider from configuration.

    Never falls back to simulated/mock SMS in development, staging, or production.
    """
    name = (provider_name if provider_name is not None else settings.SMS_PROVIDER or "").strip().lower()
    if name == "msg91":
        return Msg91Provider()
    if name == "2factor":
        return TwoFactorProvider()
    if name == "mock" and settings.APP_ENV.strip().lower() == "test":
        return MockSmsProvider()
    return None


def is_sms_provider_configured() -> bool:
    provider = get_sms_provider()
    return bool(provider and provider.is_configured())


def get_sms_provider_status() -> dict:
    """Safe diagnostic summary (never returns secrets)."""
    name = (settings.SMS_PROVIDER or "").strip().lower()
    provider = get_sms_provider()
    if not provider:
        return {
            "provider": name or "unconfigured",
            "configured": False,
            "missing": ["SMS_PROVIDER (msg91 or 2factor)"],
            "dlt_sender_id_set": bool((settings.SMS_SENDER_ID or "").strip()),
            "dlt_entity_id_set": bool((settings.SMS_ENTITY_ID or "").strip()),
            "dlt_template_id_set": bool((settings.SMS_DLT_TEMPLATE_ID or settings.SMS_TEMPLATE_ID or "").strip()),
        }
    return {
        "provider": provider.provider_name,
        "configured": provider.is_configured(),
        "missing": provider.missing_configuration(),
        "dlt_sender_id_set": bool((settings.SMS_SENDER_ID or "").strip()),
        "dlt_entity_id_set": bool((settings.SMS_ENTITY_ID or "").strip()),
        "dlt_template_id_set": bool((settings.SMS_DLT_TEMPLATE_ID or settings.SMS_TEMPLATE_ID or "").strip()),
    }
