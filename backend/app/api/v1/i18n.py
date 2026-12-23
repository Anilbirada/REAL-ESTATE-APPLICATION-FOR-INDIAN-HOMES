"""
INDIAN HOMES PROPERTIES — Multilingual Preference & Dynamic Content Translation API
- GET  /api/v1/user/language-preference  (and /api/user/language-preference)
- PUT  /api/v1/user/language-preference  (and /api/user/language-preference)
- POST /api/v1/translate                 (and /api/translate)
"""
import hashlib
import html
import json
import urllib.request
import urllib.parse
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, rate_limit
from app.db.session import get_db
from app.models.system import ContentTranslation
from app.models.users import User, UserProfile
from app.services.audit import log_audit

router = APIRouter(tags=["Internationalization"])

SUPPORTED_LANGUAGES = ("en-IN", "kn-IN", "hi-IN")
SUPPORTED_LANGUAGE_META = [
    {"code": "en-IN", "short": "en", "name": "English", "native_name": "English"},
    {"code": "kn-IN", "short": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ"},
    {"code": "hi-IN", "short": "hi", "name": "Hindi", "native_name": "हिन्दी"},
]
SHORT_TO_CANONICAL = {
    "en": "en-IN",
    "en-in": "en-IN",
    "kn": "kn-IN",
    "kn-in": "kn-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
}
PROVIDER_LANG_CODE = {
    "en-IN": "en",
    "kn-IN": "kn",
    "hi-IN": "hi",
}


class LanguagePreferenceUpdate(BaseModel):
    preferred_language: str = Field(min_length=2, max_length=16)


class DynamicTranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    target_language: str = Field(min_length=2, max_length=16)
    source_language: Optional[str] = Field(default="auto", max_length=16)


def _normalize_language(raw: str) -> str:
    canonical = SHORT_TO_CANONICAL.get(raw.strip().lower())
    if not canonical or canonical not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language '{raw}'. Allowed values: {', '.join(SUPPORTED_LANGUAGES)}.",
        )
    return canonical


@router.get("/user/language-preference")
def get_language_preference(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
    lang = (profile.preferred_language if profile and profile.preferred_language else "en-IN")
    if lang not in SUPPORTED_LANGUAGES:
        lang = "en-IN"
    return {
        "preferred_language": lang,
        "supported_languages": SUPPORTED_LANGUAGE_META,
    }


@router.put("/user/language-preference")
def update_language_preference(
    payload: LanguagePreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    canonical = _normalize_language(payload.preferred_language)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
    if not profile:
        profile = UserProfile(user_id=current_user.id, preferred_language=canonical)
        db.add(profile)
    else:
        profile.preferred_language = canonical

    log_audit(
        db,
        user_id=current_user.id,
        action="user.language_preference_update",
        entity_type="user_profile",
        entity_id=current_user.id,
        details=f"preferred_language={canonical}",
    )
    db.commit()
    return {
        "preferred_language": canonical,
        "supported_languages": SUPPORTED_LANGUAGE_META,
        "message": "Language preference updated.",
    }


def _call_translation_provider(text: str, target_lang: str) -> Optional[tuple[str, str]]:
    """
    Call the configured backend translation provider safely (never exposing API keys to frontend).
    Returns (provider_name, translated_text) or None if no provider is configured.
    """
    provider = (settings.TRANSLATION_PROVIDER or "").strip().lower()
    target_short = PROVIDER_LANG_CODE[target_lang]

    if provider == "google" and settings.GOOGLE_TRANSLATE_API_KEY:
        url = (
            "https://translation.googleapis.com/language/translate/v2?"
            + urllib.parse.urlencode({"key": settings.GOOGLE_TRANSLATE_API_KEY})
        )
        body = json.dumps({"q": text, "target": target_short, "format": "text"}).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=8) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            translated = parsed["data"]["translations"][0]["translatedText"]
            return ("google", html.unescape(translated))

    if provider == "libretranslate" and settings.LIBRETRANSLATE_URL:
        endpoint = settings.LIBRETRANSLATE_URL.rstrip("/") + "/translate"
        payload = {"q": text, "source": "auto", "target": target_short, "format": "text"}
        if settings.LIBRETRANSLATE_API_KEY:
            payload["api_key"] = settings.LIBRETRANSLATE_API_KEY
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(endpoint, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=8) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            return ("libretranslate", str(parsed.get("translatedText") or text))

    return None


@router.post("/translate", dependencies=[Depends(rate_limit(30, 60))])
def translate_dynamic_content(
    payload: DynamicTranslateRequest,
    db: Session = Depends(get_db),
):
    """
    Translate dynamic user-generated property content (titles/descriptions/amenities) on demand.
    - Preserves original DB records untouched.
    - Caches translations by SHA-256(target_language + source_text).
    - Never fakes a translation if no provider is configured; gracefully falls back to original text.
    """
    target = _normalize_language(payload.target_language)
    clean_text = payload.text.strip()
    if target == "en-IN" and payload.source_language == "en-IN":
        return {
            "translated": False,
            "cached": False,
            "provider_configured": bool(settings.TRANSLATION_PROVIDER),
            "machine_translated": False,
            "target_language": target,
            "text": clean_text,
            "source_text": clean_text,
        }

    cache_key = hashlib.sha256(f"{target}::{clean_text}".encode("utf-8")).hexdigest()
    cached = db.scalar(select(ContentTranslation).where(ContentTranslation.cache_key == cache_key))
    if cached:
        return {
            "translated": True,
            "cached": True,
            "provider_configured": True,
            "provider": cached.provider,
            "machine_translated": True,
            "target_language": target,
            "text": cached.translated_text,
            "source_text": clean_text,
        }

    try:
        result = _call_translation_provider(clean_text, target)
    except Exception:
        return {
            "translated": False,
            "cached": False,
            "provider_configured": True,
            "machine_translated": False,
            "target_language": target,
            "text": clean_text,
            "source_text": clean_text,
            "message": "Translation service temporarily unavailable. Showing original content.",
        }

    if not result:
        return {
            "translated": False,
            "cached": False,
            "provider_configured": False,
            "machine_translated": False,
            "target_language": target,
            "text": clean_text,
            "source_text": clean_text,
            "message": "Dynamic translation provider is not configured. Showing original content.",
        }

    provider_name, translated_text = result
    # Prevent XSS by stripping raw angle brackets from machine output
    safe_translated = translated_text.replace("<", "&lt;").replace(">", "&gt;")
    db.add(
        ContentTranslation(
            cache_key=cache_key,
            target_language=target,
            provider=provider_name,
            source_text=clean_text,
            translated_text=safe_translated,
        )
    )
    db.commit()

    return {
        "translated": True,
        "cached": False,
        "provider_configured": True,
        "provider": provider_name,
        "machine_translated": True,
        "target_language": target,
        "text": safe_translated,
        "source_text": clean_text,
    }
