"""High-level SMS service orchestrating provider selection, delivery, and tracking."""

from typing import Optional
from sqlalchemy.orm import Session

from app.core.config import settings
from app.sms.base_provider import BaseSmsProvider, SmsDeliveryCallback, SmsSendResult
from app.sms.delivery_tracker import SmsDeliveryTracker
from app.sms.provider_factory import get_sms_provider


class SmsService:
    """Provider-independent SMS dispatch service owned by RSR Technologies."""

    def __init__(self, provider: Optional[BaseSmsProvider] = None):
        self._provider = provider

    def _resolve_provider(self) -> Optional[BaseSmsProvider]:
        return self._provider if self._provider is not None else get_sms_provider()

    def is_configured(self) -> bool:
        provider = self._resolve_provider()
        return bool(provider and provider.is_configured())

    def send_otp(
        self,
        db: Session,
        *,
        challenge_id: Optional[int],
        request_id: Optional[str],
        normalized_mobile: str,
        otp_code: str,
        purpose: str,
        expiry_minutes: Optional[int] = None,
    ) -> SmsSendResult:
        provider = self._resolve_provider()
        if not provider or not provider.is_configured():
            missing = provider.missing_configuration() if provider else ["SMS_PROVIDER"]
            res = SmsSendResult(
                success=False,
                provider=provider.provider_name if provider else (settings.SMS_PROVIDER or "unconfigured"),
                status="unconfigured",
                error_code="SMS_NOT_CONFIGURED",
                error_message=f"SMS provider not configured ({', '.join(missing)})",
            )
            SmsDeliveryTracker.record_attempt(
                db,
                challenge_id=challenge_id,
                request_id=request_id,
                normalized_mobile=normalized_mobile,
                purpose=purpose,
                result=res,
            )
            return res

        exp_min = expiry_minutes or max(1, settings.OTP_EXPIRY_SECONDS // 60)
        res = provider.send_otp(
            normalized_mobile=normalized_mobile,
            otp_code=otp_code,
            purpose=purpose,
            expiry_minutes=exp_min,
        )
        SmsDeliveryTracker.record_attempt(
            db,
            challenge_id=challenge_id,
            request_id=request_id,
            normalized_mobile=normalized_mobile,
            purpose=purpose,
            result=res,
        )
        return res

    def handle_delivery_callback(
        self,
        db: Session,
        *,
        provider_name: str,
        payload: dict,
    ) -> Optional[SmsDeliveryCallback]:
        provider = get_sms_provider(provider_name)
        if not provider:
            return None
        callback = provider.parse_delivery_callback(payload)
        if not callback:
            return None
        SmsDeliveryTracker.apply_callback(db, callback)
        return callback
