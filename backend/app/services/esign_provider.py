"""
Enterprise eSign & Karnataka e-Stamp Provider Abstraction (Phase 4C).

Distinguishes strictly between:
- Handwritten electronic acknowledgement (canvas capture + SHA-256 hash + audit log)
- Licensed CCA-recognised Indian eSign (eMudhra / NSDL / CDAC / Leegality / Digio)
- Official Karnataka e-Stamping (SHCIL / Kaveri 2.0)

Never represents a drawn signature as a legally recognised CCA digital signature.
"""
from abc import ABC, abstractmethod
import os
from typing import Any


class ESignProvider(ABC):
    provider_name: str = "abstract"
    is_legally_recognised_cca: bool = False

    @abstractmethod
    def status(self) -> dict[str, Any]:
        raise NotImplementedError


class HandwrittenElectronicAdapter(ESignProvider):
    provider_name = "handwritten_electronic"
    is_legally_recognised_cca = False

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "configured": True,
            "legally_recognised_cca": False,
            "note": "Captures drawn signature acknowledgement, consent, SHA-256 document hash, IP, and immutable audit log.",
        }


class CcaEsignAdapter(ESignProvider):
    provider_name = "cca_esign"
    is_legally_recognised_cca = True

    def status(self) -> dict[str, Any]:
        provider = (os.environ.get("ESIGN_PROVIDER") or "").strip()
        api_key = (os.environ.get("ESIGN_API_KEY") or "").strip()
        configured = bool(provider and api_key)
        missing = []
        if not provider:
            missing.append("ESIGN_PROVIDER (e.g., digio, leegality, emudhra)")
        if not api_key:
            missing.append("ESIGN_API_KEY")
        return {
            "provider": provider or "unconfigured",
            "configured": configured,
            "legally_recognised_cca": configured,
            "missing": missing,
        }


def get_esign_provider_status() -> dict[str, Any]:
    return {
        "handwritten_electronic": HandwrittenElectronicAdapter().status(),
        "cca_esign": CcaEsignAdapter().status(),
    }


def get_estamp_provider_status() -> dict[str, Any]:
    provider = (os.environ.get("ESTAMP_PROVIDER") or "").strip()
    api_key = (os.environ.get("ESTAMP_API_KEY") or "").strip()
    configured = bool(provider and api_key)
    missing = []
    if not provider:
        missing.append("ESTAMP_PROVIDER (SHCIL / Karnataka Kaveri authorised vendor)")
    if not api_key:
        missing.append("ESTAMP_API_KEY")
    return {
        "jurisdiction": "Karnataka",
        "provider": provider or "unconfigured",
        "configured": configured,
        "missing": missing,
    }
