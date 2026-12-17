import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Use an isolated temporary SQLite database for pytest
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="ih_uploads_")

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


def login_as(client: TestClient, email: str, password: str = "IndianHomes@2026") -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
