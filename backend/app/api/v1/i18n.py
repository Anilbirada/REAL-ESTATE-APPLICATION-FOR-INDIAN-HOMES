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

SUPPORTED_LANGUAGES = ("en-IN", "kn-IN", "hi-IN", "ta-IN", "te-IN")
SUPPORTED_LANGUAGE_META = [
    {"code": "en-IN", "short": "en", "name": "English", "native_name": "English"},
    {"code": "kn-IN", "short": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ"},
    {"code": "hi-IN", "short": "hi", "name": "Hindi", "native_name": "हिन्दी"},
    {"code": "ta-IN", "short": "ta", "name": "Tamil", "native_name": "தமிழ்"},
    {"code": "te-IN", "short": "te", "name": "Telugu", "native_name": "తెలుగు"},
]
SHORT_TO_CANONICAL = {
    "en": "en-IN",
    "en-in": "en-IN",
    "kn": "kn-IN",
    "kn-in": "kn-IN",
    "te": "te-IN",
    "te-in": "te-IN",
    "ta": "ta-IN",
    "ta-in": "ta-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
}
PROVIDER_LANG_CODE = {
    "en-IN": "en",
    "kn-IN": "kn",
    "te-IN": "te",
    "ta-IN": "ta",
    "hi-IN": "hi",
}


class LanguagePreferenceUpdate(BaseModel):
    preferred_language: str = Field(min_length=2, max_length=16)


class DynamicTranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    target_language: str = Field(min_length=2, max_length=16)
    source_language: Optional[str] = Field(default="auto", max_length=16)


class BatchTranslateRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=50)
    target_language: str = Field(min_length=2, max_length=16)
    source_language: Optional[str] = Field(default="auto", max_length=16)


def _detect_script_language(text: str) -> str:
    """Lightweight Unicode range detector for Kannada, Telugu, Tamil, Devanagari, or English."""
    for ch in text:
        code = ord(ch)
        if 0x0C80 <= code <= 0x0CFF:
            return "kn-IN"
        if 0x0C00 <= code <= 0x0C7F:
            return "te-IN"
        if 0x0B80 <= code <= 0x0BFF:
            return "ta-IN"
        if 0x0900 <= code <= 0x097F:
            return "hi-IN"
    return "en-IN"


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


def _call_translation_provider(text: str, target_lang: str, source_lang: str = "auto") -> Optional[tuple[str, str]]:
    """
    Call the configured backend translation provider safely (never exposing API keys to frontend).
    Returns (provider_name, translated_text) or None if no provider is configured.
    Supports: google (Cloud Translate v2), libretranslate, mymemory.
    """
    provider = (settings.TRANSLATION_PROVIDER or "").strip().lower()
    target_short = PROVIDER_LANG_CODE[target_lang]
    detected_src = _detect_script_language(text) if source_lang in ("", "auto", None) else SHORT_TO_CANONICAL.get(source_lang.strip().lower(), "en-IN")
    source_short = PROVIDER_LANG_CODE.get(detected_src, "en")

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

    if provider == "mymemory":
        if source_short == target_short:
            return ("mymemory", text)
        url = (
            "https://api.mymemory.translated.net/get?"
            + urllib.parse.urlencode({"q": text[:500], "langpair": f"{source_short}|{target_short}"})
        )
        req = urllib.request.Request(url, headers={"User-Agent": "IndianHomesProperties/1.0"}, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            translated = (parsed.get("responseData") or {}).get("translatedText")
            if translated:
                return ("mymemory", html.unescape(str(translated)))

    return None


@router.post("/translate", dependencies=[Depends(rate_limit(30, 60))])
def translate_dynamic_content(
    payload: DynamicTranslateRequest,
    db: Session = Depends(get_db),
):
    """
    Translate dynamic user-generated property content (titles/descriptions/amenities) on demand.
    - Supports bidirectional translation between English, Kannada, Telugu, and Tamil.
    - Preserves original DB records untouched.
    - Caches translations by SHA-256(target_language + source_text).
    - Never fakes a translation if no provider is configured; gracefully falls back to original text.
    """
    target = _normalize_language(payload.target_language)
    clean_text = payload.text.strip()
    detected_source = _detect_script_language(clean_text)
    explicit_src = (payload.source_language or "auto").strip().lower()
    effective_source = SHORT_TO_CANONICAL.get(explicit_src, detected_source) if explicit_src != "auto" else detected_source

    if effective_source == target:
        return {
            "translated": False,
            "cached": False,
            "provider_configured": bool(settings.TRANSLATION_PROVIDER),
            "machine_translated": False,
            "source_language": effective_source,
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
            "source_language": effective_source,
            "target_language": target,
            "text": cached.translated_text,
            "source_text": clean_text,
        }

    try:
        result = _call_translation_provider(clean_text, target, effective_source)
    except Exception:
        return {
            "translated": False,
            "cached": False,
            "provider_configured": True,
            "machine_translated": False,
            "source_language": effective_source,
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
            "source_language": effective_source,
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
        "source_language": effective_source,
        "target_language": target,
        "text": safe_translated,
        "source_text": clean_text,
    }


@router.post("/translate/batch", dependencies=[Depends(rate_limit(30, 60))])
def translate_dynamic_content_batch(
    payload: BatchTranslateRequest,
    db: Session = Depends(get_db),
):
    """
    Batch-translate up to 50 dynamic strings in a single cached request.
    Deduplicates identical texts, uses one SQL IN() lookup for ContentTranslation cache,
    and preserves original database content untouched.
    """
    target = _normalize_language(payload.target_language)
    cleaned = [t.strip()[:2000] for t in payload.texts]
    key_by_text: dict[str, str] = {}
    unique_to_lookup: list[str] = []

    for txt in cleaned:
        if not txt:
            continue
        detected = _detect_script_language(txt)
        if detected == target:
            continue
        if txt not in key_by_text:
            ck = hashlib.sha256(f"{target}::{txt}".encode("utf-8")).hexdigest()
            key_by_text[txt] = ck
            unique_to_lookup.append(txt)

    cached_map: dict[str, ContentTranslation] = {}
    if key_by_text:
        rows = db.scalars(
            select(ContentTranslation).where(ContentTranslation.cache_key.in_(list(key_by_text.values())))
        ).all()
        cached_map = {r.cache_key: r for r in rows}

    provider_configured = bool((settings.TRANSLATION_PROVIDER or "").strip())
    translated_map: dict[str, tuple[str, bool, bool]] = {}  # text -> (result_text, translated, cached)
    new_rows: list[ContentTranslation] = []

    for txt in unique_to_lookup:
        ck = key_by_text[txt]
        if ck in cached_map:
            translated_map[txt] = (cached_map[ck].translated_text, True, True)
            continue
        if not provider_configured:
            translated_map[txt] = (txt, False, False)
            continue
        try:
            res = _call_translation_provider(txt, target, _detect_script_language(txt))
            if res:
                prov, tr = res
                safe_tr = tr.replace("<", "&lt;").replace(">", "&gt;")
                translated_map[txt] = (safe_tr, True, False)
                new_rows.append(
                    ContentTranslation(
                        cache_key=ck,
                        target_language=target,
                        provider=prov,
                        source_text=txt,
                        translated_text=safe_tr,
                    )
                )
            else:
                translated_map[txt] = (txt, False, False)
        except Exception:
            translated_map[txt] = (txt, False, False)

    if new_rows:
        db.add_all(new_rows)
        db.commit()

    items = []
    for txt in cleaned:
        if not txt or txt not in translated_map:
            items.append({"source_text": txt, "text": txt, "translated": False, "cached": False})
        else:
            res_txt, is_tr, is_cached = translated_map[txt]
            items.append({"source_text": txt, "text": res_txt, "translated": is_tr, "cached": is_cached})

    return {
        "target_language": target,
        "provider_configured": provider_configured,
        "items": items,
    }
