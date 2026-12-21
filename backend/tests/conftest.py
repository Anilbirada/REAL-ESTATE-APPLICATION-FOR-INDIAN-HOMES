import os
import tempfile
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

# Ensure temp files are created on the workspace drive if system TEMP is full
_local_tmp = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".pytest_tmp")
os.makedirs(_local_tmp, exist_ok=True)
tempfile.tempdir = _local_tmp

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False, dir=_local_tmp)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ih_uploads_", dir=_local_tmp)
os.environ["REQUIRE_SMS_OTP"] = "true"

from app.main import app  # noqa: E402
from app.db.seed import seed_database  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    seed_database()
    yield
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass


@pytest.fixture(scope="module")
def client():
    from app.core.deps import _rate_buckets
    from app.api.v1.auth import _login_failures
    _rate_buckets.clear()
    _login_failures.clear()
    with TestClient(app) as c:
        yield c


def register_verified_user(
    client: TestClient,
    *,
    email: str,
    full_name: str,
    phone: str,
    password: str = "Password@2026",
    role: str = "buyer",
    country_code: str = "+91",
) -> dict:
    email_otps: list[str] = []
    sms_otps: list[str] = []
    with (
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_email_otp", side_effect=lambda t, c, purpose="": (email_otps.append(c) or True, "smtp")),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (sms_otps.append(c) or True, "sms_gateway")),
    ):
        init = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "full_name": full_name,
                "phone": phone,
                "country_code": country_code,
                "password": password,
                "confirm_password": password,
                "role": role,
                "terms_accepted": True,
            },
        )
        assert init.status_code == 201, init.text
        reg_token = init.json()["registration_token"]
        v1 = client.post(
            "/api/v1/auth/register/verify-email",
            json={"registration_token": reg_token, "otp_code": email_otps[-1]},
        )
        assert v1.status_code == 200, v1.text
        v2 = client.post(
            "/api/v1/auth/register/verify-mobile",
            json={"registration_token": reg_token, "otp_code": sms_otps[-1]},
        )
        assert v2.status_code == 200, v2.text
        assert v2.json()["account_activated"] is True
        return v2.json()


def login_with_otp(
    client: TestClient,
    *,
    identifier: str,
    password: str,
    country_code: str = "+91",
    clear_cooldown: bool = True,
) -> dict:
    if clear_cooldown:
        from datetime import datetime, timedelta, timezone
        from sqlalchemy import select
        from app.db.session import SessionLocal
        from app.models.marketplace import RecoveryOTP

        with SessionLocal() as db:
            for row in db.scalars(select(RecoveryOTP).where(RecoveryOTP.purpose == "login_otp")).all():
                row.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
            db.commit()

    captured: list[str] = []
    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.is_email_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (captured.append(c) or True, "sms_gateway")),
        patch("app.api.v1.auth.send_email_otp", side_effect=lambda t, c, purpose="": (captured.append(c) or True, "smtp")),
    ):
        payload: dict = {"password": password, "country_code": country_code}
        if "@" in identifier:
            payload["email"] = identifier
        else:
            payload["phone"] = identifier
        res = client.post("/api/v1/auth/login", json=payload)
        assert res.status_code == 200, res.text
        data = res.json()
        ver = client.post(
            "/api/v1/auth/login/verify-otp",
            json={
                "challenge_token": data["challenge_token"],
                "otp_code": captured[-1],
                "channel": data["channel"],
            },
        )
        assert ver.status_code == 200, ver.text
        return ver.json()


def login_as(client: TestClient, email: str, password: str = "IndianHomes@2026") -> dict:
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select
    from app.db.session import SessionLocal
    from app.models.marketplace import RecoveryOTP

    with SessionLocal() as db:
        for row in db.scalars(select(RecoveryOTP).where(RecoveryOTP.purpose == "login_otp")).all():
            row.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()

    data = login_with_otp(client, identifier=email, password=password)
    return {"Authorization": f"Bearer {data['access_token']}"}
