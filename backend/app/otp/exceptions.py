"""Typed exceptions raised by the RSR Technologies OTP Management Engine."""

from typing import Any, Optional


class OtpEngineError(Exception):
    """Domain error translated to structured JSON HTTP responses by API routes."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        detail: str,
        extra: Optional[dict[str, Any]] = None,
    ):
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.extra = extra or {}

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"detail": self.detail, "code": self.code}
        payload.update(self.extra)
        return payload
