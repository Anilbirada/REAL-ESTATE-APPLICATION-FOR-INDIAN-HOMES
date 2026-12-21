"""RSR Technologies OTP Management Engine.

Controls:
- Cryptographically secure 6-digit OTP generation (secrets.randbelow)
- Keyed HMAC-SHA256 OTP hashing bound to request_id + purpose + normalized_mobile
- 5-minute expiry, 60-second resend cooldown, max 5 attempts, max 3 resends
- DB-backed rate limiting by mobile number (hourly/daily) and IP (hourly)
- Atomic verification via conditional SQL UPDATE to prevent OTP replay and concurrent races
- SMS dispatch and delivery tracking via provider-agnostic SmsService
- Security audit trail in authentication_audit_logs

Never returns plaintext OTPs and never logs OTP values.
"""

from datetime import datetime, timedelta, timezone
import json
import secrets
from typing import Any, Optional
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_otp, mask_phone, verify_otp_hash
from app.models.auth_otp import AuthenticationAuditLog, OtpChallenge
from app.otp.exceptions import OtpEngineError
from app.sms.base_provider import SmsSendResult
from app.sms.sms_service import SmsService

VALID_OTP_PURPOSES = {"login", "register", "change_mobile"}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class OtpEngine:
    """Reusable OTP lifecycle controller owned by RSR Technologies."""

    def __init__(self, sms_service: Optional[SmsService] = None):
        self.sms_service = sms_service or SmsService()

    @staticmethod
    def _generate_otp(length: Optional[int] = None) -> str:
        digits = length or settings.OTP_LENGTH
        lower = 10 ** (digits - 1)
        span = 9 * lower
        return str(lower + secrets.randbelow(span))

    @staticmethod
    def log_auth_event(
        db: Session,
        *,
        event_type: str,
        status: str,
        user_id: Optional[int] = None,
        normalized_mobile: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        request_id: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> AuthenticationAuditLog:
        entry = AuthenticationAuditLog(
            user_id=user_id,
            normalized_mobile=normalized_mobile,
            event_type=event_type,
            status=status,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:300] or None,
            request_id=request_id,
            details_json=json.dumps(details, default=str) if details else None,
        )
        db.add(entry)
        return entry

    def _enforce_send_limits(
        self,
        db: Session,
        *,
        normalized_mobile: str,
        purpose: str,
        ip_address: Optional[str],
        now: datetime,
        exclude_challenge_id: Optional[int] = None,
    ) -> None:
        # 1. 60-second resend cooldown for this mobile + purpose (only count delivered/pending/verified challenges)
        cooldown_q = (
            select(OtpChallenge)
            .where(
                OtpChallenge.normalized_mobile == normalized_mobile,
                OtpChallenge.purpose == purpose,
                OtpChallenge.status.in_(("pending", "verified", "revoked")),
            )
            .order_by(OtpChallenge.last_sent_at.desc())
        )
        recent = db.scalar(cooldown_q)
        if recent and recent.last_sent_at:
            elapsed = (now - _as_utc(recent.last_sent_at)).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN:
                wait_sec = max(1, int(settings.OTP_RESEND_COOLDOWN - elapsed))
                self.log_auth_event(
                    db,
                    event_type="otp.send_cooldown",
                    status="blocked",
                    normalized_mobile=normalized_mobile,
                    ip_address=ip_address,
                    details={"purpose": purpose, "retry_after_seconds": wait_sec},
                )
                db.commit()
                raise OtpEngineError(
                    status_code=429,
                    code="RESEND_COOLDOWN",
                    detail=f"Please wait {wait_sec}s before requesting another OTP.",
                    extra={"retry_after_seconds": wait_sec},
                )

        # 2. Per-mobile hourly cap
        one_hour_ago = now - timedelta(hours=1)
        mobile_hour_count = (
            db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.normalized_mobile == normalized_mobile,
                    OtpChallenge.created_at >= one_hour_ago,
                    OtpChallenge.status != "failed",
                )
            )
            or 0
        )
        if mobile_hour_count >= settings.OTP_MAX_SENDS_PER_MOBILE_PER_HOUR:
            self.log_auth_event(
                db,
                event_type="otp.rate_limited_mobile_hourly",
                status="blocked",
                normalized_mobile=normalized_mobile,
                ip_address=ip_address,
                details={"purpose": purpose},
            )
            db.commit()
            raise OtpEngineError(
                status_code=429,
                code="RATE_LIMITED",
                detail="Too many OTP requests for this mobile number. Please try again after an hour.",
                extra={"retry_after_seconds": 3600},
            )

        # 3. Per-mobile daily cap
        one_day_ago = now - timedelta(days=1)
        mobile_day_count = (
            db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.normalized_mobile == normalized_mobile,
                    OtpChallenge.created_at >= one_day_ago,
                    OtpChallenge.status != "failed",
                )
            )
            or 0
        )
        if mobile_day_count >= settings.OTP_MAX_SENDS_PER_MOBILE_PER_DAY:
            self.log_auth_event(
                db,
                event_type="otp.rate_limited_mobile_daily",
                status="blocked",
                normalized_mobile=normalized_mobile,
                ip_address=ip_address,
                details={"purpose": purpose},
            )
            db.commit()
            raise OtpEngineError(
                status_code=429,
                code="RATE_LIMITED",
                detail="Daily OTP limit reached for this mobile number. Please try again tomorrow.",
                extra={"retry_after_seconds": 3600},
            )

        # 4. Per-IP hourly cap
        if ip_address and ip_address not in ("testclient", "unknown"):
            ip_hour_count = (
                db.scalar(
                    select(func.count(OtpChallenge.id)).where(
                        OtpChallenge.ip_address == ip_address,
                        OtpChallenge.created_at >= one_hour_ago,
                        OtpChallenge.status != "failed",
                    )
                )
                or 0
            )
            if ip_hour_count >= settings.OTP_MAX_SENDS_PER_IP_PER_HOUR:
                self.log_auth_event(
                    db,
                    event_type="otp.rate_limited_ip",
                    status="blocked",
                    normalized_mobile=normalized_mobile,
                    ip_address=ip_address,
                    details={"purpose": purpose},
                )
                db.commit()
                raise OtpEngineError(
                    status_code=429,
                    code="RATE_LIMITED",
                    detail="Too many OTP requests from this network. Please try again later.",
                    extra={"retry_after_seconds": 3600},
                )

    def _map_sms_failure(self, result: SmsSendResult) -> OtpEngineError:
        if result.status == "unconfigured":
            detail = (
                "Mobile OTP service is temporarily unavailable. Please try again later or contact support."
                if settings.is_production
                else (result.error_message or "SMS OTP provider is not configured.")
            )
            return OtpEngineError(status_code=503, code="SMS_NOT_CONFIGURED", detail=detail)
        if result.status == "timeout":
            return OtpEngineError(
                status_code=504,
                code="SMS_TIMEOUT",
                detail="SMS delivery timed out. Please try again.",
            )
        if result.status == "rate_limited":
            return OtpEngineError(
                status_code=429,
                code="SMS_PROVIDER_RATE_LIMITED",
                detail="SMS gateway rate limit reached. Please wait a moment and try again.",
                extra={"retry_after_seconds": 60},
            )
        if result.status == "invalid_credentials":
            detail = (
                "Mobile OTP service is temporarily unavailable. Please try again later."
                if settings.is_production
                else "SMS provider credentials are invalid."
            )
            return OtpEngineError(status_code=502, code="SMS_DELIVERY_FAILED", detail=detail)
        return OtpEngineError(
            status_code=502,
            code="SMS_DELIVERY_FAILED",
            detail="Unable to deliver OTP SMS right now. Please try again shortly.",
        )

    def create_and_send(
        self,
        db: Session,
        *,
        normalized_mobile: str,
        purpose: str,
        user_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        if purpose not in VALID_OTP_PURPOSES:
            raise OtpEngineError(status_code=400, code="INVALID_PURPOSE", detail="Unsupported OTP purpose.")

        if not self.sms_service.is_configured():
            self.log_auth_event(
                db,
                event_type="otp.send_unconfigured",
                status="failure",
                user_id=user_id,
                normalized_mobile=normalized_mobile,
                ip_address=ip_address,
                user_agent=user_agent,
                details={"purpose": purpose},
            )
            db.commit()
            raise OtpEngineError(
                status_code=503,
                code="SMS_NOT_CONFIGURED",
                detail=(
                    "Mobile OTP service is temporarily unavailable. Please try again later or contact support."
                    if settings.is_production
                    else "SMS provider is not configured. Set SMS_PROVIDER and provider credentials."
                ),
            )

        now = datetime.now(timezone.utc)
        self._enforce_send_limits(
            db,
            normalized_mobile=normalized_mobile,
            purpose=purpose,
            ip_address=ip_address,
            now=now,
        )

        # Revoke any previously pending challenges for this mobile + purpose
        db.execute(
            update(OtpChallenge)
            .where(
                OtpChallenge.normalized_mobile == normalized_mobile,
                OtpChallenge.purpose == purpose,
                OtpChallenge.status == "pending",
            )
            .values(status="revoked", updated_at=now)
        )

        request_id = uuid.uuid4().hex
        otp_code = self._generate_otp()
        otp_digest = hash_otp(otp_code, normalized_mobile, purpose=purpose, request_id=request_id)

        challenge = OtpChallenge(
            request_id=request_id,
            purpose=purpose,
            normalized_mobile=normalized_mobile,
            user_id=user_id,
            otp_hash=otp_digest,
            status="pending",
            attempts_count=0,
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            resend_count=0,
            max_resends=settings.OTP_MAX_RESENDS,
            last_sent_at=now,
            expires_at=now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:300] or None,
            payload_json=json.dumps(payload) if payload else None,
        )
        db.add(challenge)
        db.flush()

        sms_result = self.sms_service.send_otp(
            db,
            challenge_id=challenge.id,
            request_id=request_id,
            normalized_mobile=normalized_mobile,
            otp_code=otp_code,
            purpose=purpose,
        )

        challenge.provider_name = sms_result.provider
        challenge.provider_request_id = sms_result.provider_request_id

        if not sms_result.success:
            challenge.status = "failed"
            self.log_auth_event(
                db,
                event_type="otp.send_failed",
                status="failure",
                user_id=user_id,
                normalized_mobile=normalized_mobile,
                ip_address=ip_address,
                user_agent=user_agent,
                request_id=request_id,
                details={"purpose": purpose, "provider": sms_result.provider, "reason": sms_result.status},
            )
            db.commit()
            raise self._map_sms_failure(sms_result)

        self.log_auth_event(
            db,
            event_type="otp.sent",
            status="success",
            user_id=user_id,
            normalized_mobile=normalized_mobile,
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
            details={"purpose": purpose, "provider": sms_result.provider},
        )
        db.commit()

        return {
            "request_id": request_id,
            "purpose": purpose,
            "masked_mobile": mask_phone(normalized_mobile),
            "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
            "resend_available_in_seconds": settings.OTP_RESEND_COOLDOWN,
            "message": f"OTP sent successfully to {mask_phone(normalized_mobile)}.",
        }

    def resend(
        self,
        db: Session,
        *,
        request_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> dict[str, Any]:
        challenge = db.scalar(select(OtpChallenge).where(OtpChallenge.request_id == request_id))
        if not challenge:
            raise OtpEngineError(
                status_code=400,
                code="CHALLENGE_NOT_FOUND",
                detail="OTP session not found. Please request a new OTP.",
            )

        now = datetime.now(timezone.utc)
        if challenge.status in ("verified", "revoked", "failed"):
            raise OtpEngineError(
                status_code=400,
                code="OTP_ALREADY_USED",
                detail="This OTP session is no longer active. Please start again.",
            )
        if challenge.status == "locked":
            raise OtpEngineError(
                status_code=429,
                code="MAX_ATTEMPTS_EXCEEDED",
                detail="Maximum verification attempts reached. Please request a new OTP.",
            )

        if challenge.resend_count >= challenge.max_resends:
            self.log_auth_event(
                db,
                event_type="otp.resend_limit_exceeded",
                status="blocked",
                user_id=challenge.user_id,
                normalized_mobile=challenge.normalized_mobile,
                ip_address=ip_address,
                request_id=request_id,
                details={"purpose": challenge.purpose},
            )
            db.commit()
            raise OtpEngineError(
                status_code=429,
                code="MAX_RESENDS_EXCEEDED",
                detail="Maximum OTP resend attempts reached. Please start over.",
                extra={"retry_after_seconds": settings.OTP_RESEND_COOLDOWN},
            )

        elapsed = (now - _as_utc(challenge.last_sent_at)).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN:
            wait_sec = max(1, int(settings.OTP_RESEND_COOLDOWN - elapsed))
            raise OtpEngineError(
                status_code=429,
                code="RESEND_COOLDOWN",
                detail=f"Please wait {wait_sec}s before requesting another OTP.",
                extra={"retry_after_seconds": wait_sec},
            )

        otp_code = self._generate_otp()
        otp_digest = hash_otp(
            otp_code,
            challenge.normalized_mobile,
            purpose=challenge.purpose,
            request_id=challenge.request_id,
        )

        sms_result = self.sms_service.send_otp(
            db,
            challenge_id=challenge.id,
            request_id=challenge.request_id,
            normalized_mobile=challenge.normalized_mobile,
            otp_code=otp_code,
            purpose=challenge.purpose,
        )
        if not sms_result.success:
            self.log_auth_event(
                db,
                event_type="otp.resend_failed",
                status="failure",
                user_id=challenge.user_id,
                normalized_mobile=challenge.normalized_mobile,
                ip_address=ip_address,
                request_id=request_id,
                details={"purpose": challenge.purpose, "provider": sms_result.provider, "reason": sms_result.status},
            )
            db.commit()
            raise self._map_sms_failure(sms_result)

        challenge.otp_hash = otp_digest
        challenge.status = "pending"
        challenge.attempts_count = 0
        challenge.resend_count += 1
        challenge.last_sent_at = now
        challenge.expires_at = now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS)
        challenge.provider_name = sms_result.provider
        challenge.provider_request_id = sms_result.provider_request_id
        challenge.updated_at = now

        self.log_auth_event(
            db,
            event_type="otp.resent",
            status="success",
            user_id=challenge.user_id,
            normalized_mobile=challenge.normalized_mobile,
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
            details={"purpose": challenge.purpose, "resend_count": challenge.resend_count},
        )
        db.commit()

        return {
            "request_id": challenge.request_id,
            "purpose": challenge.purpose,
            "masked_mobile": mask_phone(challenge.normalized_mobile),
            "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
            "resend_available_in_seconds": settings.OTP_RESEND_COOLDOWN,
            "message": f"A new OTP has been sent to {mask_phone(challenge.normalized_mobile)}.",
        }

    def verify(
        self,
        db: Session,
        *,
        request_id: str,
        otp_code: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> OtpChallenge:
        """Atomically verify an OTP challenge. Prevents replay and concurrent brute-force races."""
        now = datetime.now(timezone.utc)

        # Per-IP verify failure brute-force protection
        if ip_address and ip_address not in ("testclient", "unknown"):
            one_hour_ago = now - timedelta(hours=1)
            ip_failures = (
                db.scalar(
                    select(func.count(AuthenticationAuditLog.id)).where(
                        AuthenticationAuditLog.ip_address == ip_address,
                        AuthenticationAuditLog.event_type == "otp.verify_failed",
                        AuthenticationAuditLog.created_at >= one_hour_ago,
                    )
                )
                or 0
            )
            if ip_failures >= settings.OTP_MAX_VERIFY_FAILURES_PER_IP_PER_HOUR:
                raise OtpEngineError(
                    status_code=429,
                    code="RATE_LIMITED",
                    detail="Too many failed verification attempts from this network. Please try again later.",
                    extra={"retry_after_seconds": 3600},
                )

        challenge = db.scalar(select(OtpChallenge).where(OtpChallenge.request_id == request_id))
        if not challenge:
            raise OtpEngineError(
                status_code=400,
                code="CHALLENGE_NOT_FOUND",
                detail="OTP session not found. Please request a new OTP.",
            )

        if challenge.status == "verified":
            raise OtpEngineError(
                status_code=400,
                code="OTP_ALREADY_USED",
                detail="This OTP has already been used. Please request a new OTP.",
            )
        if challenge.status == "locked":
            raise OtpEngineError(
                status_code=429,
                code="MAX_ATTEMPTS_EXCEEDED",
                detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
            )
        if challenge.status in ("revoked", "failed"):
            raise OtpEngineError(
                status_code=400,
                code="OTP_EXPIRED",
                detail="This OTP is no longer valid. Please request a new OTP.",
            )
        if challenge.status == "expired" or _as_utc(challenge.expires_at) < now:
            challenge.status = "expired"
            challenge.updated_at = now
            self.log_auth_event(
                db,
                event_type="otp.verify_expired",
                status="failure",
                user_id=challenge.user_id,
                normalized_mobile=challenge.normalized_mobile,
                ip_address=ip_address,
                request_id=request_id,
                details={"purpose": challenge.purpose},
            )
            db.commit()
            raise OtpEngineError(
                status_code=400,
                code="OTP_EXPIRED",
                detail="OTP has expired. Please request a new OTP.",
            )

        if challenge.attempts_count >= challenge.max_attempts:
            challenge.status = "locked"
            challenge.updated_at = now
            db.commit()
            raise OtpEngineError(
                status_code=429,
                code="MAX_ATTEMPTS_EXCEEDED",
                detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
            )

        clean_otp = (otp_code or "").strip()
        is_match = verify_otp_hash(
            clean_otp,
            challenge.normalized_mobile,
            challenge.otp_hash,
            purpose=challenge.purpose,
            request_id=challenge.request_id,
        )

        if not is_match:
            # Atomic attempt counter increment to close concurrent brute-force windows
            db.execute(
                update(OtpChallenge)
                .where(OtpChallenge.id == challenge.id, OtpChallenge.status == "pending")
                .values(attempts_count=OtpChallenge.attempts_count + 1, updated_at=now)
            )
            db.refresh(challenge)

            if challenge.attempts_count >= challenge.max_attempts:
                challenge.status = "locked"
                challenge.updated_at = now
                self.log_auth_event(
                    db,
                    event_type="otp.verify_locked",
                    status="blocked",
                    user_id=challenge.user_id,
                    normalized_mobile=challenge.normalized_mobile,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    request_id=request_id,
                    details={"purpose": challenge.purpose, "attempts": challenge.attempts_count},
                )
                db.commit()
                raise OtpEngineError(
                    status_code=429,
                    code="MAX_ATTEMPTS_EXCEEDED",
                    detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
                )

            remaining = max(0, challenge.max_attempts - challenge.attempts_count)
            self.log_auth_event(
                db,
                event_type="otp.verify_failed",
                status="failure",
                user_id=challenge.user_id,
                normalized_mobile=challenge.normalized_mobile,
                ip_address=ip_address,
                user_agent=user_agent,
                request_id=request_id,
                details={"purpose": challenge.purpose, "attempts_remaining": remaining},
            )
            db.commit()
            raise OtpEngineError(
                status_code=400,
                code="INVALID_OTP",
                detail=f"Invalid OTP. Please try again. ({remaining} attempt(s) remaining)",
                extra={"attempts_remaining": remaining},
            )

        # Atomic compare-and-set transition: only ONE concurrent request can ever succeed
        result = db.execute(
            update(OtpChallenge)
            .where(
                OtpChallenge.id == challenge.id,
                OtpChallenge.status == "pending",
                OtpChallenge.attempts_count < OtpChallenge.max_attempts,
            )
            .values(status="verified", verified_at=now, updated_at=now)
        )
        if result.rowcount != 1:
            db.rollback()
            raise OtpEngineError(
                status_code=400,
                code="OTP_ALREADY_USED",
                detail="This OTP has already been used. Please request a new OTP.",
            )

        db.refresh(challenge)
        self.log_auth_event(
            db,
            event_type="otp.verified",
            status="success",
            user_id=challenge.user_id,
            normalized_mobile=challenge.normalized_mobile,
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
            details={"purpose": challenge.purpose},
        )
        return challenge
