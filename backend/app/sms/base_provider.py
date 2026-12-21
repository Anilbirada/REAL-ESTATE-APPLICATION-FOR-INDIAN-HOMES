"""Abstract base contract and result structures for SMS OTP providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


class SmsConfigurationError(RuntimeError):
    """Raised when the configured SMS provider is missing required credentials or DLT config."""


@dataclass(frozen=True)
class SmsSendResult:
    """Normalized outcome of an SMS OTP send attempt. Never includes the plaintext OTP."""

    success: bool
    provider: str
    status: str  # sent | failed | timeout | rate_limited | invalid_credentials | rejected | unconfigured
    provider_request_id: Optional[str] = None
    http_status: Optional[int] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    sender_id: Optional[str] = None
    template_id: Optional[str] = None
    dlt_entity_id: Optional[str] = None


@dataclass(frozen=True)
class SmsDeliveryCallback:
    """Normalized delivery report (DLR) parsed from a provider webhook."""

    provider: str
    provider_request_id: str
    status: str  # delivered | failed | sent | rejected
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    delivered_at: Optional[datetime] = None


class BaseSmsProvider(ABC):
    """Abstract adapter interface that every SMS gateway provider implements."""

    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True iff all credentials and DLT identifiers required to send live SMS are present."""

    @abstractmethod
    def missing_configuration(self) -> list[str]:
        """Return names of missing environment variables required for this provider."""

    @abstractmethod
    def send_otp(
        self,
        *,
        normalized_mobile: str,
        otp_code: str,
        purpose: str,
        expiry_minutes: int = 5,
    ) -> SmsSendResult:
        """Dispatch a 6-digit OTP SMS to normalized_mobile (E.164, e.g. +919876543210).

        Implementations MUST NEVER log otp_code or provider secrets.
        """

    def parse_delivery_callback(self, payload: dict[str, Any]) -> Optional[SmsDeliveryCallback]:
        """Parse a provider-specific delivery report webhook payload into SmsDeliveryCallback."""
        return None
