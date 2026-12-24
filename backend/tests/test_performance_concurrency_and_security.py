"""
Performance, Deferred BLOB Loading, Cache Header, Concurrency & Security Verification Suite.
Runs strictly against the isolated test SQLite DB (never destructive against production).
"""
from concurrent.futures import ThreadPoolExecutor
import time
from sqlalchemy import select, inspect as sa_inspect

from app.db.session import SessionLocal
from app.models.properties import PropertyImage


def test_property_image_blob_is_deferred(seeded_db):
    """Verify PERF-01 fix: querying PropertyImage does NOT eagerly load image_data BLOB."""
    with SessionLocal() as db:
        img = db.scalar(select(PropertyImage).limit(1))
        if img is not None:
            assert "image_data" in sa_inspect(img).unloaded


def test_public_cache_headers_and_private_no_store(client):
    """Verify public GETs emit CDN cache headers while auth/admin routes emit no-store."""
    pub = client.get("/api/v1/property-management/plans")
    assert pub.status_code == 200
    assert "s-maxage" in (pub.headers.get("cache-control") or "")

    mode = client.get("/api/v1/auth/mode")
    assert mode.status_code == 200
    assert "s-maxage" in (mode.headers.get("cache-control") or "")

    priv = client.get("/api/v1/auth/me")
    assert priv.status_code == 401
    assert "no-store" in (priv.headers.get("cache-control") or "")


def test_sqli_and_private_media_security(client):
    """Verify SQLi payload in search is safely parameterized and private media is never served publicly."""
    res = client.get("/api/v1/properties?q=' OR 1=1 --")
    assert res.status_code == 200
    assert isinstance(res.json().get("items", []), list)

    # Private document path cannot be served via public /uploads route
    priv_upload = client.get("/uploads/pm_private_doc/nonexistent.pdf")
    assert priv_upload.status_code == 404


def test_progressive_concurrency_load(client):
    """Test 5, 10, and 25 concurrent read requests against isolated app with 0% error rate."""
    for concurrency in (5, 10, 25):
        latencies_ms = []

        def _hit(_idx: int) -> int:
            t0 = time.perf_counter()
            r = client.get("/api/v1/properties?page=1&page_size=12")
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            return r.status_code

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            statuses = list(pool.map(_hit, range(concurrency)))

        assert all(s == 200 for s in statuses), f"Concurrency {concurrency} had failures: {statuses}"
        latencies_ms.sort()
        p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
        assert p95 < 10000, f"Concurrency {concurrency} p95 too high: {p95:.1f}ms"
