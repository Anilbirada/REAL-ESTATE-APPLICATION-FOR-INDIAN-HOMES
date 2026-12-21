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
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    UPLOAD_DIR: str = "/tmp/uploads" if os.environ.get("VERCEL") == "1" else "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 10

    PAYMENT_PROVIDER: str = "razorpay_test"
    RAZORPAY_KEY_ID: str = "rzp_test_indianhomes_demo"
    RAZORPAY_KEY_SECRET: str = ""

    GOOGLE_MAPS_API_KEY: str = ""
    REQUIRE_SMS_OTP: bool = False  # Set to true when SMS_PROVIDER credentials are configured
    SMS_PROVIDER: str = ""  # "msg91", "2factor", or "custom"
    SMS_PROVIDER_URL: str = ""
    SMS_API_KEY: str = ""
    SMS_AUTH_KEY: str = ""
    SMS_SENDER_ID: str = "INDHOM"
    SMS_TEMPLATE_ID: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "INDIAN HOMES PROPERTIES"
    SMTP_USE_TLS: bool = True

    COOKIE_SECURE: bool = False

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
