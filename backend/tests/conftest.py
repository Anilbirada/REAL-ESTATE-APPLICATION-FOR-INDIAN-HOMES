import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Ensure temp files are created on the workspace drive if system TEMP is full
_local_tmp = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".pytest_tmp")
os.makedirs(_local_tmp, exist_ok=True)
tempfile.tempdir = _local_tmp

_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False, dir=_local_tmp)
_tmp_db.close()
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ih_uploads_", dir=_local_tmp)
os.environ["SMS_PROVIDER"] = "mock"
os.environ["OTP_HASH_SECRET"] = "test-only-rsr-otp-hash-secret-minimum-32-bytes-0001"
os.environ["SMS_WEBHOOK_SECRET"] = "test-webhook-secret"

from app.main import app  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.sms.providers.mock import MockSmsProvider  # noqa: E402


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
    _rate_buckets.clear()
    MockSmsProvider.reset()
    with TestClient(app) as c:
        yield c


def _clear_otp_cooldown_for(norm_mobile: str) -> None:
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select
    from app.db.session import SessionLocal
    from app.models.auth_otp import OtpChallenge

    with SessionLocal() as db:
        for row in db.scalars(
            select(OtpChallenge).where(OtpChallenge.normalized_mobile == norm_mobile)
        ).all():
            row.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=120)
            row.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()


def register_verified_user(
    client: TestClient,
    *,
    email: str | None = None,
    full_name: str,
    phone: str,
    password: str = "",  # ignored in OTP-only mode; kept for backwards-compatible helper signature
    role: str = "buyer",
    country_code: str = "+91",
) -> dict:
    from app.core.security import normalize_phone

    norm = normalize_phone(phone, country_code)
    assert norm
    _clear_otp_cooldown_for(norm)

    payload = {
        "purpose": "register",
        "mobile": phone,
        "country_code": country_code,
        "full_name": full_name,
        "role": role,
        "terms_accepted": True,
    }
    if email:
        payload["email"] = email

    send_res = client.post("/api/v1/otp/send", json=payload)
    assert send_res.status_code == 200, send_res.text
    req_id = send_res.json()["request_id"]
    otp = MockSmsProvider.last_otp_for(norm)
    assert otp and len(otp) == 6

    ver_res = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": otp})
    assert ver_res.status_code == 200, ver_res.text
    return ver_res.json()


def login_with_otp(
    client: TestClient,
    *,
    identifier: str,
    password: str = "",  # ignored in OTP-only mode
    country_code: str = "+91",
    clear_cooldown: bool = True,
) -> dict:
    from sqlalchemy import select, func
    from app.db.session import SessionLocal
    from app.models.users import User
    from app.core.security import normalize_phone

    mobile = identifier
    if "@" in identifier:
        with SessionLocal() as db:
            u = db.scalar(select(User).where(func.lower(User.email) == identifier.strip().lower()))
            assert u and (u.normalized_mobile or u.phone), f"Seeded user {identifier} has no mobile"
            mobile = u.normalized_mobile or u.phone

    norm = normalize_phone(mobile, country_code)
    assert norm
    if clear_cooldown:
        _clear_otp_cooldown_for(norm)

    send_res = client.post(
        "/api/v1/otp/send",
        json={"purpose": "login", "mobile": mobile, "country_code": country_code},
    )
    assert send_res.status_code == 200, send_res.text
    req_id = send_res.json()["request_id"]
    otp = MockSmsProvider.last_otp_for(norm)
    assert otp and len(otp) == 6

    ver_res = client.post("/api/v1/otp/verify", json={"request_id": req_id, "otp": otp})
    assert ver_res.status_code == 200, ver_res.text
    return ver_res.json()


def login_as(client: TestClient, email_or_mobile: str, password: str = "") -> dict:
    data = login_with_otp(client, identifier=email_or_mobile)
    # Clear cookies on the shared TestClient so Bearer-header tests can switch users/guests cleanly
    client.cookies.clear()
    return {"Authorization": f"Bearer {data['access_token']}"}
