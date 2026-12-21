"""2Factor.in V1 SMS OTP API adapter with Indian DLT template support.

Endpoint:
  GET https://2factor.in/API/V1/{api_key}/SMS/{phone}/{otp}/{template_name}
  (or without template_name if using default approved transactional route)

Required env vars:
  - SMS_API_KEY
Optional DLT env vars:
  - SMS_TEMPLATE_ID (2Factor approved custom OTP template name)
  - SMS_SENDER_ID
  - SMS_ENTITY_ID
"""

from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.sms.base_provider import BaseSmsProvider, SmsDeliveryCallback, SmsSendResult


class TwoFactorProvider(BaseSmsProvider):
    provider_name = "2factor"
    DEFAULT_BASE_URL = "https://2factor.in/API/V1"

    def _api_key(self) -> str:
        return (settings.SMS_API_KEY or settings.SMS_AUTH_KEY or "").strip()

    def _template_name(self) -> str:
        return (settings.SMS_TEMPLATE_ID or "").strip()

    def missing_configuration(self) -> list[str]:
        missing: list[str] = []
        if not self._api_key():
            missing.append("SMS_API_KEY")
        return missing

    def is_configured(self) -> bool:
        return len(self.missing_configuration()) == 0

    def send_otp(
        self,
        *,
        normalized_mobile: str,
        otp_code: str,
        purpose: str,
        expiry_minutes: int = 5,
    ) -> SmsSendResult:
        if not self.is_configured():
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="unconfigured",
                error_code="SMS_NOT_CONFIGURED",
                error_message=f"Missing configuration: {', '.join(self.missing_configuration())}",
            )

        base_url = (settings.SMS_PROVIDER_URL or self.DEFAULT_BASE_URL).strip().rstrip("/")
        api_key_seg = quote(self._api_key(), safe="")
        mobile_seg = quote(normalized_mobile.strip(), safe="+")
        otp_seg = quote(otp_code.strip(), safe="")
        tpl = self._template_name()
        if tpl:
            url = f"{base_url}/{api_key_seg}/SMS/{mobile_seg}/{otp_seg}/{quote(tpl, safe='')}"
        else:
            url = f"{base_url}/{api_key_seg}/SMS/{mobile_seg}/{otp_seg}"

        sender_id = (settings.SMS_SENDER_ID or "").strip() or None
        entity_id = (settings.SMS_ENTITY_ID or "").strip() or None

        try:
            with httpx.Client(timeout=settings.SMS_TIMEOUT_SECONDS) as client:
                resp = client.get(url)
        except httpx.TimeoutException:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="timeout",
                error_code="SMS_TIMEOUT",
                error_message="2Factor request timed out.",
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )
        except httpx.HTTPError:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="failed",
                error_code="SMS_NETWORK_ERROR",
                error_message="Network error communicating with 2Factor.",
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )

        if resp.status_code in (401, 403):
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="invalid_credentials",
                http_status=resp.status_code,
                error_code="SMS_INVALID_CREDENTIALS",
                error_message="2Factor rejected the configured API key.",
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )

        if resp.status_code == 429:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="rate_limited",
                http_status=resp.status_code,
                error_code="SMS_PROVIDER_RATE_LIMITED",
                error_message="2Factor rate limit exceeded.",
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )

        data: dict[str, Any] = {}
        try:
            if resp.content:
                parsed = resp.json()
                if isinstance(parsed, dict):
                    data = parsed
        except Exception:
            data = {}

        if resp.status_code >= 400:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="failed",
                http_status=resp.status_code,
                error_code="SMS_HTTP_ERROR",
                error_message=str(data.get("Details") or f"2Factor HTTP {resp.status_code}")[:300],
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )

        status_str = str(data.get("Status", "")).strip().lower()
        details = str(data.get("Details", "")).strip()
        if status_str != "success":
            status_label = (
                "invalid_credentials"
                if any(k in details.lower() for k in ("invalid api key", "unauthorized"))
                else "rejected"
            )
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status=status_label,
                http_status=resp.status_code,
                error_code="SMS_GATEWAY_REJECTED",
                error_message=(details or "2Factor rejected OTP request")[:300],
                sender_id=sender_id,
                template_id=tpl or None,
                dlt_entity_id=entity_id,
            )

        return SmsSendResult(
            success=True,
            provider=self.provider_name,
            status="sent",
            provider_request_id=details or None,
            http_status=resp.status_code,
            sender_id=sender_id,
            template_id=tpl or None,
            dlt_entity_id=entity_id,
        )

    def parse_delivery_callback(self, payload: dict[str, Any]) -> Optional[SmsDeliveryCallback]:
        req_id = str(payload.get("session_id") or payload.get("Details") or payload.get("request_id") or "").strip()
        if not req_id:
            return None
        raw_status = str(payload.get("status") or payload.get("Status") or "").strip().lower()
        if raw_status in {"delivered", "success"}:
            status_val = "delivered"
        elif raw_status in {"failed", "error", "undelivered"}:
            status_val = "failed"
        else:
            status_val = "sent"
        return SmsDeliveryCallback(
            provider=self.provider_name,
            provider_request_id=req_id,
            status=status_val,
            error_message=str(payload.get("reason") or payload.get("error") or "")[:300] or None,
            delivered_at=datetime.now(timezone.utc) if status_val == "delivered" else None,
        )
