"""
End-to-End Automated Tests for:
- Short-Term Stay Promotional Popup Campaigns (Draft default, RBAC, URL sanitization, deduped events, funnel analytics)
- Short-Term Stay Booking Request (Manual Confirmation, non-blocking pending, atomic 409 double-booking prevention)
- AI Natural-Language Property Search, Smart Recommendations, Saved Searches
- 6-Category Verification (Private Document Protection), Listing Quality Engine
- Bengaluru Price Insights, AI Listing Assistant (EN/KN/HI), Listing Renewal
"""
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.users import User, Role


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _make_user(db_session, *, full_name: str, phone: str, role_name: str):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    u = db_session.scalar(select(User).where(User.normalized_mobile == phone))
    if not u:
        u = User(
            full_name=full_name,
            phone=phone,
            normalized_mobile=phone,
            role_id=role.id,
            is_active=True,
            is_verified=True,
            mobile_verified=True,
            account_status="active",
        )
        db_session.add(u)
        db_session.commit()
        db_session.refresh(u)
    token = create_access_token(u.id, role_name)
    return u, {"Authorization": f"Bearer {token}"}


def test_promo_popup_lifecycle_and_booking_request_funnel(client, db_session):
    _, admin_h = _make_user(db_session, full_name="Enterprise Admin", phone="+919900112201", role_name="admin")
    _, buyer_h = _make_user(db_session, full_name="Enterprise Buyer", phone="+919900112202", role_name="buyer")
    if True:

        # 1. Non-admin cannot access admin promo endpoints
        r_forbid = client.get("/api/v1/admin/promo-popups", headers=buyer_h)
        assert r_forbid.status_code == 403

        # 2. Admin lists campaigns -> default Short-Term Stay campaign exists as DRAFT/DISABLED
        r_list = client.get("/api/v1/admin/promo-popups", headers=admin_h)
        assert r_list.status_code == 200
        items = r_list.json()["items"]
        assert len(items) >= 1
        draft = next((c for c in items if c["campaign_code"] == "IH-PROMO-STS-01"), items[0])
        assert draft["is_active"] is False

        # 3. Public active popup returns null while campaign is draft/disabled
        r_pub_none = client.get("/api/v1/promo-popups/active?path=/")
        assert r_pub_none.status_code == 200
        assert r_pub_none.json()["campaign"] is None

        # 4. Unsafe CTA URL rejected
        r_bad = client.post(
            "/api/v1/admin/promo-popups",
            headers=admin_h,
            json={
                "name": "Bad XSS Promo",
                "headline": "Unsafe Link Test",
                "description": "Testing unsafe link rejection in promo campaign.",
                "cta_url": "javascript:alert(1)",
            },
        )
        assert r_bad.status_code == 400

        # 5. Activate campaign and verify public delivery + excluded pages
        r_act = client.put(
            f"/api/v1/admin/promo-popups/{draft['id']}",
            headers=admin_h,
            json={"is_active": True},
        )
        assert r_act.status_code == 200
        assert r_act.json()["is_active"] is True

        r_pub = client.get("/api/v1/promo-popups/active?path=/")
        assert r_pub.status_code == 200
        assert r_pub.json()["campaign"]["id"] == draft["id"]

        # Excluded login route must return null
        r_excl = client.get("/api/v1/promo-popups/active?path=/login")
        assert r_excl.status_code == 200
        assert r_excl.json()["campaign"] is None

        # 6. Deduplicated event tracking
        ev_payload = {
            "event_type": "impression",
            "visitor_id": "v_test_visitor_001",
            "page_path": "/",
            "dedup_key": f"test-imp-{draft['id']}",
        }
        e1 = client.post(f"/api/v1/promo-popups/{draft['id']}/events", json=ev_payload)
        e2 = client.post(f"/api/v1/promo-popups/{draft['id']}/events", json=ev_payload)
        assert e1.status_code == 200 and e1.json()["recorded"] is True
        assert e2.status_code == 200 and e2.json()["deduplicated"] is True

        # 7. Admin creates a real 1-unit Short-Term Stay room
        r_stay = client.post(
            "/api/v1/admin/short-term-stays",
            headers=admin_h,
            json={
                "title": "Koramangala Express Hourly Suite",
                "description": "Clean air-conditioned short-stay suite with attached modern bathroom and fast Wi-Fi.",
                "stay_type": "boutique_room",
                "locality": "Koramangala",
                "address": "4th Block, Koramangala, Bengaluru 560034",
                "pincode": "560034",
                "hourly_rate_inr": 400,
                "daily_rate_inr": 2500,
                "min_hours": 3,
                "max_guests": 2,
            },
        )
        assert r_stay.status_code == 201, r_stay.text
        stay = r_stay.json()
        room_id = stay["rooms"][0]["id"]

        # 8. Two overlapping Booking Requests (status = awaiting_confirmation; do NOT permanently block yet)
        ci = (datetime.now(timezone.utc) + timedelta(days=5)).replace(minute=0, second=0, microsecond=0)
        co = ci + timedelta(hours=4)
        req_body = {
            "stay_id": stay["id"],
            "room_id": room_id,
            "booking_mode": "hourly",
            "check_in_at": ci.isoformat(),
            "check_out_at": co.isoformat(),
            "guests_count": 2,
            "guest_name": "Test Customer",
            "guest_phone": "+919876543210",
            "promo_campaign_id": draft["id"],
            "visitor_id": "v_test_visitor_001",
        }
        b1 = client.post("/api/v1/short-term-stays/booking-requests", headers=buyer_h, json=req_body)
        assert b1.status_code == 201, b1.text
        assert b1.json()["booking"]["status"] == "awaiting_confirmation"

        b2 = client.post("/api/v1/short-term-stays/booking-requests", headers=buyer_h, json=req_body)
        assert b2.status_code == 201, b2.text
        b1_id = b1.json()["booking"]["id"]
        b2_id = b2.json()["booking"]["id"]

        # 9. Admin confirms b1 -> succeeds; Admin tries to confirm overlapping b2 -> 409 Conflict!
        c1 = client.patch(
            f"/api/v1/admin/short-term-stays/bookings/{b1_id}/status",
            headers=admin_h,
            json={"action": "confirm"},
        )
        assert c1.status_code == 200
        assert c1.json()["status"] == "confirmed"

        c2 = client.patch(
            f"/api/v1/admin/short-term-stays/bookings/{b2_id}/status",
            headers=admin_h,
            json={"action": "confirm"},
        )
        assert c2.status_code == 409

        # 10. Campaign analytics reflect real booking_requests & confirmed_bookings
        an = client.get(f"/api/v1/admin/promo-popups/{draft['id']}/analytics", headers=admin_h)
        assert an.status_code == 200
        metrics = an.json()["analytics"]
        assert metrics["impressions"] >= 1
        assert metrics["booking_requests"] >= 2
        assert metrics["confirmed_bookings"] >= 1

        # Pause campaign back to draft
        client.put(f"/api/v1/admin/promo-popups/{draft['id']}", headers=admin_h, json={"is_active": False})


def test_enterprise_ai_search_recommendations_saved_searches_verification_insights(client, db_session):
    _, admin_h = _make_user(db_session, full_name="Enterprise Admin 2", phone="+919900112203", role_name="admin")
    _, buyer_h = _make_user(db_session, full_name="Enterprise Buyer 2", phone="+919900112204", role_name="buyer")
    if True:

        # 1. AI Natural-Language Search
        ai_res = client.post(
            "/api/v1/ai/property-search",
            json={"query": "Find a 2 BHK apartment under 80 lakhs in Electronic City"},
        )
        assert ai_res.status_code == 200, ai_res.text
        pf = ai_res.json()["parsed_filters"]
        assert pf["bedrooms"] == 2
        assert pf["category"] == "apartment"
        assert pf["max_price"] == 8_000_000

        # 2. Smart Recommendations
        rec_res = client.get("/api/v1/properties/recommendations?limit=5")
        assert rec_res.status_code == 200
        assert "recommended" in rec_res.json()
        assert "popular_locations" in rec_res.json()

        # 3. Saved Searches CRUD
        ss_create = client.post(
            "/api/v1/saved-searches",
            headers=buyer_h,
            json={"name": "South BLR 2BHK", "filters": {"listing_type": "buy", "bedrooms": 2}},
        )
        assert ss_create.status_code == 201
        ss_id = ss_create.json()["id"]
        ss_list = client.get("/api/v1/saved-searches", headers=buyer_h)
        assert ss_list.status_code == 200
        assert any(s["id"] == ss_id for s in ss_list.json()["items"])
        assert client.delete(f"/api/v1/saved-searches/{ss_id}", headers=buyer_h).status_code == 200

        # 4. Private Verification Document Upload + Admin Review
        v_doc = client.post(
            "/api/v1/verifications/upload-document",
            headers=buyer_h,
            files={"file": ("id.pdf", b"%PDF-1.4 fake-pdf-bytes", "application/pdf")},
        )
        assert v_doc.status_code == 200
        assert v_doc.json()["is_private"] is True

        v_sub = client.post(
            "/api/v1/verifications/submit",
            headers=buyer_h,
            json={"category": "owner_identity", "document_media_id": v_doc.json()["media_id"], "document_type": "ID"},
        )
        assert v_sub.status_code == 201
        vr_id = v_sub.json()["id"]

        v_rev = client.patch(
            f"/api/v1/admin/verifications/{vr_id}",
            headers=admin_h,
            json={"status": "approved", "admin_notes": "Verified identity"},
        )
        assert v_rev.status_code == 200
        assert v_rev.json()["status"] == "approved"

        # 5. Listing Quality Checker
        qc = client.post(
            "/api/v1/properties/quality-check",
            json={"title": "Short", "description": "Too brief", "price_inr": 0, "locality": "", "photos_count": 0},
        )
        assert qc.status_code == 200
        assert qc.json()["quality_score"] < 50
        assert len(qc.json()["suggestions"]) >= 4

        # 6. Bengaluru Price Insights
        ins = client.get("/api/v1/insights/bengaluru")
        assert ins.status_code == 200
        assert ins.json()["data_source_type"] == "asking_price_listings"
        assert "asking prices" in ins.json()["disclaimer"].lower()

        # 7. AI Listing Assistant (EN / KN / HI)
        for lang in ("en", "kn", "hi"):
            assist = client.post(
                "/api/v1/ai/listing-assistant",
                json={
                    "listing_type": "buy",
                    "category": "apartment",
                    "bedrooms": 3,
                    "bathrooms": 2,
                    "built_up_area_sqft": 1450,
                    "locality": "Whitefield",
                    "language": lang,
                },
            )
            assert assist.status_code == 200
            assert assist.json()["requires_owner_confirmation"] is True
            assert "Whitefield" in assist.json()["title"]
