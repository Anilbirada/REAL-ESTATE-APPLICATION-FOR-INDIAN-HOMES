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


def normalize_phone(phone: Optional[str]) -> Optional[str]:
    """Canonical mobile number normalization (Indian +91 standard + international E.164).
    Treats '9876543210', '+91 9876543210', '+91-9876543210', '09876543210', and '919876543210'
    as the exact same canonical number '+919876543210'.
    """
    if phone is None:
        return None
    raw = phone.strip()
    if not raw:
        return None
    digits = re.sub(r"\D+", "", raw)
    if not digits:
        return None
    # 10-digit Indian mobile number (starts with 6-9)
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    # 11-digit Indian number with leading 0 (e.g., 09876543210)
    if len(digits) == 11 and digits[0] == "0" and digits[1] in "6789":
        return f"+91{digits[1:]}"
    # 12-digit Indian number with 91 prefix (e.g., 919876543210)
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+{digits}"
    # Generic international or landline fallback
    return f"+{digits}" if raw.startswith("+") else digits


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


def create_access_token(subject: str, role: str, extra: Optional[dict[str, Any]] = None) -> str:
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
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(subject: str, role: str) -> str:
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
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def generate_secure_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)


def sign_payment_payload(order_id: str, payment_id: str) -> str:
    secret = (settings.RAZORPAY_KEY_SECRET or settings.SECRET_KEY).encode("utf-8")
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_payment_signature(order_id: str, payment_id: str, signature: str) -> bool:
    expected = sign_payment_payload(order_id, payment_id)
    return hmac.compare_digest(expected, signature)
