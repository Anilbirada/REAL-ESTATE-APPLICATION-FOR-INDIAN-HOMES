"""
Enterprise 7-Role RBAC Matrix, Observability Headers, /health Integration Matrix,
and 50-Concurrent-User Isolated Load Verification.
"""
from concurrent.futures import ThreadPoolExecutor
import time
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


def _role_hdr(db, role_name: str, idx: int) -> dict:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, description=role_name)
        db.add(role)
        db.flush()
    email = f"ent7.{role_name}.{idx}@example.com"
    u = db.scalar(select(User).where(User.email == email))
    if not u:
        u = User(
            full_name=f"Enterprise {role_name.title()}",
            email=email,
            phone=f"+9198444400{idx:02d}",
            password_hash="otp_test_hash",
            role_id=role.id,
            is_active=True,
            is_verified=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
    return {"Authorization": f"Bearer {create_access_token(u.id, role.name)}"}


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_observability_headers_and_health_integrations(client):
    res = client.get("/health", headers={"X-Request-ID": "trace-ent-001"})
    assert res.status_code == 200
    assert res.headers.get("x-request-id") == "trace-ent-001"
    assert float(res.headers.get("x-response-time-ms") or -1) >= 0

    body = res.json()
    assert body["database"] == "ok"
    assert "db_latency_ms" in body
    ints = body["integrations"]
    for key in ("sms", "whatsapp", "esign", "estamp", "payment"):
        assert key in ints
    # Handwritten electronic is explicitly NOT legally recognised CCA eSign
    assert ints["esign"]["handwritten_electronic"]["legally_recognised_cca"] is False


def test_seven_roles_independent_rbac_matrix(client, db_session):
    sa_hdr = _role_hdr(db_session, "super_admin", 1)
    ad_hdr = _role_hdr(db_session, "admin", 2)
    pm_hdr = _role_hdr(db_session, "property_manager", 3)
    ow_hdr = _role_hdr(db_session, "owner", 4)
    tn_hdr = _role_hdr(db_session, "tenant", 5)
    sp_hdr = _role_hdr(db_session, "agent", 6)
    cu_hdr = _role_hdr(db_session, "buyer", 7)

    # Admin / Staff routes
    for hdr in (sa_hdr, ad_hdr, pm_hdr):
        assert client.get("/api/v1/admin/property-management/overview", headers=hdr).status_code == 200
    for hdr in (ow_hdr, tn_hdr, sp_hdr, cu_hdr):
        assert client.get("/api/v1/admin/property-management/overview", headers=hdr).status_code == 403

    # Executive Dashboard: Staff & Agents allowed; Owner/Tenant/Buyer blocked
    for hdr in (sa_hdr, ad_hdr, pm_hdr, sp_hdr):
        assert client.get("/api/v1/executive/dashboard", headers=hdr).status_code == 200
    for hdr in (ow_hdr, tn_hdr, cu_hdr):
        assert client.get("/api/v1/executive/dashboard", headers=hdr).status_code == 403

    # Owner Control Center & Guidance
    assert client.get("/api/v1/property-management/owner/overview", headers=ow_hdr).status_code == 200
    assert client.get("/api/v1/property-management/owner/guidance", headers=ow_hdr).status_code == 200

    # Tenant Portal
    assert client.get("/api/v1/tenant-portal/overview", headers=tn_hdr).status_code == 200

    # Service Provider Portal
    assert client.get("/api/v1/property-management/provider/jobs", headers=sp_hdr).status_code == 200

    # Normal customer can browse public listings & plans
    assert client.get("/api/v1/property-management/plans", headers=cu_hdr).status_code == 200
    assert client.get("/api/v1/properties?page=1&page_size=5", headers=cu_hdr).status_code == 200


def test_50_concurrent_users_isolated_load(client):
    latencies = []

    def _req(_i: int) -> int:
        t0 = time.perf_counter()
        r = client.get("/api/v1/property-management/plans")
        latencies.append((time.perf_counter() - t0) * 1000.0)
        return r.status_code

    with ThreadPoolExecutor(max_workers=50) as pool:
        codes = list(pool.map(_req, range(50)))

    assert all(c == 200 for c in codes), f"Non-200 responses under 50 concurrent users: {set(codes)}"
    latencies.sort()
    p50 = latencies[24]
    p95 = latencies[47]
    assert p50 < 5000 and p95 < 10000


def test_homepage_bundle_and_100_concurrent_users(client):
    """Verify /homepage-bundle returns all 6 sections in 1 call and handles 100 concurrent cached requests."""
    r = client.get("/api/v1/homepage-bundle")
    assert r.status_code == 200, r.text
    body = r.json()
    for key in ("regions", "localities", "featured", "company_managed", "resale", "zero_brokerage"):
        assert key in body
    assert "s-maxage" in (r.headers.get("cache-control") or "")

    latencies = []

    def _hit(_i: int) -> int:
        t0 = time.perf_counter()
        resp = client.get("/api/v1/homepage-bundle")
        latencies.append((time.perf_counter() - t0) * 1000.0)
        return resp.status_code

    with ThreadPoolExecutor(max_workers=100) as pool:
        codes = list(pool.map(_hit, range(100)))

    assert all(c == 200 for c in codes), f"Failures under 100 concurrent users: {set(codes)}"
    latencies.sort()
    p50 = latencies[49]
    p95 = latencies[94]
    assert p50 < 2000 and p95 < 5000
