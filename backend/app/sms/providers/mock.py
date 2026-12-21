"""Test-only SMS provider. Strictly forbidden in production and staging environments."""

import secrets
from typing import Optional

from app.core.config import settings
from app.sms.base_provider import BaseSmsProvider, SmsSendResult


class MockSmsProvider(BaseSmsProvider):
    """In-memory mock SMS provider for automated pytest suites only."""

    provider_name = "mock"
    # Stored only in test process memory; never logged and never allowed outside APP_ENV=test
    sent_messages: list[dict[str, str]] = []
    forced_result: Optional[SmsSendResult] = None

    @classmethod
    def reset(cls) -> None:
        cls.sent_messages.clear()
        cls.forced_result = None

    @classmethod
    def last_otp_for(cls, normalized_mobile: str) -> Optional[str]:
        for msg in reversed(cls.sent_messages):
            if msg["normalized_mobile"] == normalized_mobile:
                return msg["otp_code"]
        return None

    def missing_configuration(self) -> list[str]:
        if settings.APP_ENV.strip().lower() != "test":
            return ["MockSmsProvider is only permitted when APP_ENV=test"]
        return []

    def is_configured(self) -> bool:
        return settings.APP_ENV.strip().lower() == "test"

    def send_otp(
        self,
        *,
        normalized_mobile: str,
        otp_code: str,
        purpose: str,
        expiry_minutes: int = 5,
    ) -> SmsSendResult:
        if settings.APP_ENV.strip().lower() != "test":
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="unconfigured",
                error_code="MOCK_FORBIDDEN",
                error_message="Mock SMS delivery is forbidden outside automated tests.",
            )

        if self.forced_result is not None:
            return self.forced_result

        req_id = f"mock-{secrets.token_hex(8)}"
        self.sent_messages.append(
            {
                "request_id": req_id,
                "normalized_mobile": normalized_mobile,
                "otp_code": otp_code,
                "purpose": purpose,
            }
        )
        return SmsSendResult(
            success=True,
            provider=self.provider_name,
            status="sent",
            provider_request_id=req_id,
            http_status=200,
            sender_id=settings.SMS_SENDER_ID or "INDHOM",
            template_id=settings.SMS_TEMPLATE_ID or "TEST_TPL",
            dlt_entity_id=settings.SMS_ENTITY_ID or None,
        )
