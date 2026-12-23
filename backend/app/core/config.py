import os
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "INDIAN HOMES API"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "sqlite:////tmp/indian_homes.db"
        if os.environ.get("VERCEL") == "1"
        else "sqlite:///./indian_homes.db"
    )
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = "dev-only-change-in-production-indian-homes-secret-key-2026"
    ALGORITHM: str = "HS256"
    # Short-lived access tokens; refresh tokens rotate on every use.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SESSION_ABSOLUTE_LIFETIME_DAYS: int = 30
    REFRESH_REUSE_GRACE_SECONDS: int = 30
    RECENT_AUTH_MINUTES: int = 15  # required freshness for sensitive actions (mobile change)

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    UPLOAD_DIR: str = "/tmp/uploads" if os.environ.get("VERCEL") == "1" else "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    PAYMENT_PROVIDER: str = "razorpay_test"
    RAZORPAY_KEY_ID: str = "rzp_test_indianhomes_demo"
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    GOOGLE_MAPS_API_KEY: str = ""

    # --- Optional Dynamic Content Translation Provider ---
    TRANSLATION_PROVIDER: str = ""  # "google" | "libretranslate"
    GOOGLE_TRANSLATE_API_KEY: str = ""
    LIBRETRANSLATE_URL: str = ""
    LIBRETRANSLATE_API_KEY: str = ""

    # --- WhatsApp Business Cloud API (Meta) ---
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_API_VERSION: str = "v20.0"

    # --- Authentication Mode ---
    # "otp": 100% passwordless mobile OTP-only (default; requires SMS_PROVIDER)
    # "password": temporary free mobile + password mode until SMS/DLT is activated
    AUTH_MODE: str = "otp"

    # --- RSR Technologies OTP engine ---
    OTP_HASH_SECRET: str = ""  # REQUIRED in production (>= 32 random chars); keyed HMAC for OTP hashes
    OTP_LENGTH: int = 6
    OTP_EXPIRY_SECONDS: int = 300
    OTP_RESEND_COOLDOWN: int = 60
    OTP_MAX_ATTEMPTS: int = 5
    OTP_MAX_RESENDS: int = 3
    OTP_MAX_SENDS_PER_MOBILE_PER_HOUR: int = 5
    OTP_MAX_SENDS_PER_MOBILE_PER_DAY: int = 10
    OTP_MAX_SENDS_PER_IP_PER_HOUR: int = 20
    OTP_MAX_VERIFY_FAILURES_PER_IP_PER_HOUR: int = 30

    # --- SMS gateway (provider-agnostic) ---
    SMS_PROVIDER: str = ""  # "msg91" | "2factor" ("mock" is accepted only when APP_ENV=test)
    SMS_PROVIDER_URL: str = ""  # optional override of the provider base URL
    SMS_API_KEY: str = ""  # 2Factor API key (or MSG91 auth key)
    SMS_AUTH_KEY: str = ""  # MSG91 authkey (preferred name for MSG91)
    SMS_SENDER_ID: str = ""  # DLT-approved 6-char sender header, e.g. INDHOM
    SMS_TEMPLATE_ID: str = ""  # MSG91 OTP template id / 2Factor approved template name
    SMS_ENTITY_ID: str = ""  # DLT Principal Entity ID (PE ID)
    SMS_DLT_TEMPLATE_ID: str = ""  # DLT Content Template ID registered on the operator portal
    SMS_TIMEOUT_SECONDS: float = 8.0
    SMS_WEBHOOK_SECRET: str = ""  # shared secret for delivery-report callbacks

    # Operator bootstrap for the very first Super Admin
    BOOTSTRAP_SUPERADMIN_MOBILE: str = ""
    BOOTSTRAP_SUPERADMIN_NAME: str = "Super Admin"
    BOOTSTRAP_SUPERADMIN_PASSWORD: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "INDIAN HOMES PROPERTIES"
    SMTP_USE_TLS: bool = True

    COOKIE_SECURE: bool = False
    COOKIE_DOMAIN: str = ""
    COOKIE_SAMESITE: str = "lax"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() in {"production", "prod", "staging"}

    @property
    def cookies_secure(self) -> bool:
        return bool(self.COOKIE_SECURE or self.is_production)

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
