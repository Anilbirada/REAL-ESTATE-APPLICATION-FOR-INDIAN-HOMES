from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Integer, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OtpChallenge(Base):
    """RSR Technologies OTP challenge record. Stores keyed HMAC hash only — never plaintext OTP."""
    __tablename__ = "otp_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # login | register | change_mobile
    normalized_mobile: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending | verified | expired | locked | revoked | failed

    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    resend_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_resends: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    last_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    provider_name: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    provider_request_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)

    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    # JSON-encoded registration or change_mobile context (never contains OTP)
    payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_otp_challenges_mobile_purpose_status", "normalized_mobile", "purpose", "status"),
        Index("ix_otp_challenges_mobile_created", "normalized_mobile", "created_at"),
        Index("ix_otp_challenges_ip_created", "ip_address", "created_at"),
    )


class SmsDeliveryLog(Base):
    """Tracks every outbound SMS attempt and provider delivery status without exposing OTP values."""
    __tablename__ = "sms_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    challenge_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("otp_challenges.id", ondelete="SET NULL"), nullable=True, index=True
    )
    request_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    normalized_mobile: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)

    provider_request_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(30), default="queued", nullable=False, index=True
    )  # queued | sent | delivered | failed | timeout | rate_limited | invalid_credentials | rejected
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    sender_id: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    template_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dlt_entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuthenticationAuditLog(Base):
    """Dedicated security audit trail for all OTP and session lifecycle events."""
    __tablename__ = "authentication_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    normalized_mobile: Mapped[Optional[str]] = mapped_column(String(25), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # success | failure | blocked
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    request_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (
        Index("ix_auth_audit_ip_event_created", "ip_address", "event_type", "created_at"),
    )
