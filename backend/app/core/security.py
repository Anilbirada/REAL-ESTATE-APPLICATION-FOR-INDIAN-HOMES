from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import secrets
import hashlib
import hmac
import re
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from app.core.config import settings


def normalize_email(email: str) -> str:
    """Canonical lowercase, whitespace-trimmed email address."""
    return (email or "").strip().lower()


def normalize_phone(phone: Optional[str], country_code: Optional[str] = None) -> Optional[str]:
    """Canonical mobile number normalization (Indian +91 standard + international E.164).
    Treats '9876543210', '+91 9876543210', '+91-98765-43210', '09876543210',
    '919876543210', and '00919876543210' as the exact same canonical number '+919876543210'.
    """
    if phone is None:
        return None
    raw = phone.strip()
    if not raw:
        return None
    digits = re.sub(r"\D+", "", raw)
    if not digits:
        return None

    cc = (country_code or "+91").strip()
    cc_digits = re.sub(r"\D+", "", cc) or "91"

    # Explicit international '+' prefix
    if raw.startswith("+"):
        # Handle +91 09876543210 or +91 9876543210
        if digits.startswith("91"):
            rest = digits[2:]
            if len(rest) == 11 and rest[0] == "0" and rest[1] in "6789":
                return f"+91{rest[1:]}"
            if len(rest) == 10 and rest[0] in "6789":
                return f"+91{rest}"
        return f"+{digits}"

    # 0091 prefix (international dialing format)
    if digits.startswith("0091") and len(digits) == 14 and digits[4] in "6789":
        return f"+91{digits[4:]}"

    # Indian mobile formats (default or +91 country code)
    if cc_digits == "91":
        if len(digits) == 10 and digits[0] in "6789":
            return f"+91{digits}"
        if len(digits) == 11 and digits[0] == "0" and digits[1] in "6789":
            return f"+91{digits[1:]}"
        if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
            return f"+{digits}"
        if country_code:
            return f"+91{digits}"
        return digits

    # Non-India country code provided
    if digits.startswith(cc_digits) and len(digits) > len(cc_digits) + 5:
        return f"+{digits}"
    return f"+{cc_digits}{digits}"


def is_valid_indian_mobile(phone: Optional[str], country_code: Optional[str] = "+91") -> bool:
    """Strict Indian +91 10-digit mobile number validation (starts with 6, 7, 8, or 9)."""
    cc_digits = re.sub(r"\D+", "", (country_code or "+91").strip())
    if cc_digits != "91":
        return False
    norm = normalize_phone(phone, "+91")
    if not norm or not norm.startswith("+91"):
        return False
    local = norm[3:]
    return len(local) == 10 and local.isdigit() and local[0] in "6789"


def is_valid_mobile_number(phone: Optional[str], country_code: Optional[str] = None) -> bool:
    """Validate normalized mobile number: +91 must be 10 digits starting with 6-9; international 8-15 digits."""
    norm = normalize_phone(phone, country_code)
    if not norm:
        return False
    if norm.startswith("+91"):
        local = norm[3:]
        return len(local) == 10 and local.isdigit() and local[0] in "6789"
    digits = re.sub(r"\D+", "", norm)
    return 8 <= len(digits) <= 15


def phone_lookup_variants(phone: Optional[str]) -> set[str]:
    """Return canonical and legacy formatted variants to match existing unnormalized DB rows."""
    norm = normalize_phone(phone)
    if not norm:
        return set()
    variants = {norm}
    if phone:
        variants.add(phone.strip())
    if norm.startswith("+91") and len(norm) == 13:
        local10 = norm[3:]
        variants.update({
            local10,
            f"0{local10}",
            f"91{local10}",
            f"+91-{local10}",
            f"+91 {local10}",
        })
    return variants

ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(
    subject: str,
    role: str,
    session_id: Optional[str] = None,
    auth_time: Optional[int] = None,
    extra: Optional[dict[str, Any]] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(12),
    }
    if session_id:
        payload["sid"] = session_id
    if auth_time is not None:
        payload["auth_time"] = auth_time
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(subject: str, role: str, session_id: Optional[str] = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(16),
    }
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def generate_secure_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)


def _otp_hmac_key() -> bytes:
    """Dedicated OTP HMAC key; falls back to domain-separated derivation of SECRET_KEY if unset."""
    if settings.OTP_HASH_SECRET and settings.OTP_HASH_SECRET.strip():
        return settings.OTP_HASH_SECRET.strip().encode("utf-8")
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        b"rsr-technologies-otp-hmac-key-v1",
        hashlib.sha256,
    ).digest()


def hash_otp(otp_code: str, target: str, purpose: str = "", request_id: str = "") -> str:
    """Compute keyed HMAC-SHA256 hash of an OTP bound to its request_id, purpose, and normalized target."""
    key = _otp_hmac_key()
    parts = [p.strip().lower() for p in (purpose, target, request_id) if p and p.strip()]
    scope = ":".join(parts)
    msg = f"{scope}|{otp_code.strip()}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_otp_hash(
    otp_code: str,
    target: str,
    stored_hash: str,
    purpose: str = "",
    request_id: str = "",
) -> bool:
    expected = hash_otp(otp_code, target, purpose=purpose, request_id=request_id)
    return hmac.compare_digest(expected, stored_hash)


def mask_email(email: Optional[str]) -> str:
    """Mask email for display, e.g. an***@gmail.com."""
    if not email or "@" not in email:
        return ""
    local, domain = email.strip().split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


def mask_phone(phone: Optional[str]) -> str:
    """Mask mobile number for display, e.g. +91 ******3210."""
    if not phone:
        return ""
    clean = phone.strip()
    if clean.startswith("+91") and len(clean) >= 7:
        return f"+91 ******{clean[-4:]}"
    if len(clean) >= 4:
        return f"{'*' * max(4, len(clean) - 4)}{clean[-4:]}"
    return "****"


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Enforce production password complexity: >=8 chars, upper, lower, digit, special char."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return False, "Password must include at least one number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must include at least one special character."
    return True, ""


def sign_payment_payload(order_id: str, payment_id: str) -> str:
    secret = (settings.RAZORPAY_KEY_SECRET or settings.SECRET_KEY).encode("utf-8")
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_payment_signature(order_id: str, payment_id: str, signature: str) -> bool:
    expected = sign_payment_payload(order_id, payment_id)
    return hmac.compare_digest(expected, signature)
