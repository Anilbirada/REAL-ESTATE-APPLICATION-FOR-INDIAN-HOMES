"""MSG91 v5 OTP API adapter with Indian DLT compliance support.

Endpoint: POST https://control.msg91.com/api/v5/otp
Required env vars:
  - SMS_AUTH_KEY (or SMS_API_KEY)
  - SMS_TEMPLATE_ID (DLT-mapped MSG91 template ID containing ##OTP##)
Recommended DLT env vars:
  - SMS_SENDER_ID (6-char DLT header, e.g. INDHOM)
  - SMS_ENTITY_ID (DLT Principal Entity ID)
  - SMS_DLT_TEMPLATE_ID (DLT Content Template ID)
"""

from datetime import datetime, timezone
import re
from typing import Any, Optional

import httpx

from app.core.config import settings
from app.sms.base_provider import BaseSmsProvider, SmsDeliveryCallback, SmsSendResult


def _digits_indian_mobile(phone: str) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if len(digits) == 10 and digits[0] in "6789":
        return f"91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    return digits


class Msg91Provider(BaseSmsProvider):
    provider_name = "msg91"
    DEFAULT_URL = "https://control.msg91.com/api/v5/otp"

    def _auth_key(self) -> str:
        return (settings.SMS_AUTH_KEY or settings.SMS_API_KEY or "").strip()

    def _template_id(self) -> str:
        return (settings.SMS_TEMPLATE_ID or "").strip()

    def _sender_id(self) -> str:
        return (settings.SMS_SENDER_ID or "").strip()

    def _entity_id(self) -> str:
        return (settings.SMS_ENTITY_ID or "").strip()

    def missing_configuration(self) -> list[str]:
        missing: list[str] = []
        if not self._auth_key():
            missing.append("SMS_AUTH_KEY (or SMS_API_KEY)")
        if not self._template_id():
            missing.append("SMS_TEMPLATE_ID")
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

        url = (settings.SMS_PROVIDER_URL or self.DEFAULT_URL).strip()
        mobile = _digits_indian_mobile(normalized_mobile)
        headers = {
            "Content-Type": "application/json",
            "authkey": self._auth_key(),
        }
        # MSG91 v5 accepts template_id, mobile, otp, otp_expiry as query params and/or JSON body
        params: dict[str, Any] = {
            "template_id": self._template_id(),
            "mobile": mobile,
            "otp": otp_code,
            "otp_expiry": expiry_minutes,
            "otp_length": len(otp_code),
        }
        payload: dict[str, Any] = {
            "template_id": self._template_id(),
            "mobile": mobile,
            "otp": otp_code,
            "otp_expiry": expiry_minutes,
        }
        if self._sender_id():
            payload["sender"] = self._sender_id()
        if self._entity_id():
            payload["DLT_TE_ID"] = (settings.SMS_DLT_TEMPLATE_ID or "").strip() or self._template_id()

        try:
            with httpx.Client(timeout=settings.SMS_TIMEOUT_SECONDS) as client:
                resp = client.post(url, params=params, json=payload, headers=headers)
        except httpx.TimeoutException:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="timeout",
                error_code="SMS_TIMEOUT",
                error_message="MSG91 request timed out.",
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
            )
        except httpx.HTTPError:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="failed",
                error_code="SMS_NETWORK_ERROR",
                error_message="Network error communicating with MSG91.",
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
            )

        if resp.status_code in (401, 403):
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="invalid_credentials",
                http_status=resp.status_code,
                error_code="SMS_INVALID_CREDENTIALS",
                error_message="MSG91 rejected the configured credentials.",
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
            )

        if resp.status_code == 429:
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status="rate_limited",
                http_status=resp.status_code,
                error_code="SMS_PROVIDER_RATE_LIMITED",
                error_message="MSG91 rate limit exceeded.",
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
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
                error_message=str(data.get("message") or f"MSG91 HTTP {resp.status_code}")[:300],
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
            )

        resp_type = str(data.get("type", "")).strip().lower()
        if resp_type == "error":
            msg = str(data.get("message") or "MSG91 rejected OTP request")[:300]
            status_label = (
                "invalid_credentials"
                if any(k in msg.lower() for k in ("authkey", "unauthorized", "invalid key"))
                else "rejected"
            )
            return SmsSendResult(
                success=False,
                provider=self.provider_name,
                status=status_label,
                http_status=resp.status_code,
                error_code="SMS_GATEWAY_REJECTED",
                error_message=msg,
                sender_id=self._sender_id() or None,
                template_id=self._template_id() or None,
                dlt_entity_id=self._entity_id() or None,
            )

        req_id = str(data.get("request_id") or data.get("message") or "").strip() or None
        return SmsSendResult(
            success=True,
            provider=self.provider_name,
            status="sent",
            provider_request_id=req_id,
            http_status=resp.status_code,
            sender_id=self._sender_id() or None,
            template_id=self._template_id() or None,
            dlt_entity_id=self._entity_id() or None,
        )

    def parse_delivery_callback(self, payload: dict[str, Any]) -> Optional[SmsDeliveryCallback]:
        req_id = str(payload.get("request_id") or payload.get("requestId") or "").strip()
        if not req_id:
            return None
        raw_status = str(payload.get("status") or payload.get("desc") or "").strip().lower()
        if raw_status in {"1", "delivered", "success", "delivrd"}:
            status_val = "delivered"
        elif raw_status in {"2", "failed", "undelivered", "rejected", "error"}:
            status_val = "failed"
        else:
            status_val = "sent"
        return SmsDeliveryCallback(
            provider=self.provider_name,
            provider_request_id=req_id,
            status=status_val,
            error_code=str(payload.get("code") or "")[:60] or None,
            error_message=str(payload.get("description") or payload.get("desc") or "")[:300] or None,
            delivered_at=datetime.now(timezone.utc) if status_val == "delivered" else None,
        )
