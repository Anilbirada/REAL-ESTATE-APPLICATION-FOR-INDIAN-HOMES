"""SMS delivery tracking and provider delivery-report (DLR) callback handling."""

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth_otp import SmsDeliveryLog
from app.sms.base_provider import SmsDeliveryCallback, SmsSendResult


class SmsDeliveryTracker:
    """Persists sanitized SMS delivery attempts and updates status on provider callbacks."""

    @staticmethod
    def record_attempt(
        db: Session,
        *,
        challenge_id: Optional[int],
        request_id: Optional[str],
        normalized_mobile: str,
        purpose: str,
        result: SmsSendResult,
    ) -> SmsDeliveryLog:
        entry = SmsDeliveryLog(
            challenge_id=challenge_id,
            request_id=request_id,
            provider=result.provider,
            normalized_mobile=normalized_mobile,
            purpose=purpose,
            provider_request_id=result.provider_request_id,
            status=result.status,
            http_status=result.http_status,
            error_code=result.error_code,
            error_message=result.error_message[:500] if result.error_message else None,
            sender_id=result.sender_id,
            template_id=result.template_id,
            dlt_entity_id=result.dlt_entity_id,
        )
        db.add(entry)
        db.flush()
        return entry

    @staticmethod
    def apply_callback(db: Session, callback: SmsDeliveryCallback) -> Optional[SmsDeliveryLog]:
        log_row = db.scalar(
            select(SmsDeliveryLog)
            .where(
                SmsDeliveryLog.provider == callback.provider,
                SmsDeliveryLog.provider_request_id == callback.provider_request_id,
            )
            .order_by(SmsDeliveryLog.created_at.desc())
        )
        if not log_row:
            return None
        log_row.status = callback.status
        if callback.error_code:
            log_row.error_code = callback.error_code
        if callback.error_message:
            log_row.error_message = callback.error_message[:500]
        if callback.delivered_at:
            log_row.delivered_at = callback.delivered_at
        log_row.updated_at = datetime.now(timezone.utc)
        db.flush()
        return log_row
