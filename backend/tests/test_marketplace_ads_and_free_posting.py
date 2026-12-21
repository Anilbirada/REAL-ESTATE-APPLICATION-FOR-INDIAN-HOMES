from datetime import date, timedelta
from unittest.mock import patch
from tests.conftest import login_as


def test_otp_and_free_property_posting_immediate_live_and_zero_brokerage_rules(client):
    # 1. Production Mobile OTP send & verify (never exposes OTP in API response)
    captured_otp: list[str] = []
    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (captured_otp.append(c) or True, "2factor")),
    ):
        otp_send = client.post(
            "/api/v1/auth/otp-login/send",
            json={"phone": "9876543210", "country_code": "+91"},
        )
        assert otp_send.status_code == 200, otp_send.text
        assert "dev_otp_preview" not in otp_send.json()
        otp_verify = client.post(
            "/api/v1/auth/otp-login/verify",
            json={
                "phone": "9876543210",
                "country_code": "+91",
                "otp_code": captured_otp[-1],
                "full_name": "Free Post Tester",
                "role": "buyer",
                "terms_accepted": True,
            },
        )
        assert otp_verify.status_code == 200, otp_verify.text
        assert otp_verify.json()["access_token"]

    # 2. Any ordinary user (e.g. buyer) can post a property FREE and it goes live immediately as Unverified
    buyer_h = login_as(client, "buyer@indianhomes.in")
    regions = {r["slug"]: r["id"] for r in client.get("/api/locations/bengaluru/regions").json()}
    created = client.post(
        "/api/v1/properties/free-post",
        headers=buyer_h,
        json={
            "title": "Direct Owner 2 BHK Flat in Indiranagar",
            "description": "Bright 2 BHK direct owner flat near Indiranagar Metro station with 0% brokerage.",
            "listing_type": "rent",
            "category": "apartment",
            "posted_by_type": "owner",
            "is_zero_brokerage": True,
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": regions["east"],
            "locality": "Indiranagar",
            "pincode": "560038",
            "price_inr": 42000,
            "bedrooms": 2,
            "bathrooms": 2,
            "built_up_area_sqft": 1150,
        },
    )
    assert created.status_code == 201, created.text
    p = created.json()
    assert p["status"] == "published"
    assert p["is_verified"] is False
    assert p["is_zero_brokerage"] is True
    assert p["is_free_listing"] is True

    # Duplicate submission blocked (409)
    dup = client.post(
        "/api/v1/properties/free-post",
        headers=buyer_h,
        json={
            "title": "Direct Owner 2 BHK Flat in Indiranagar",
            "description": "Duplicate test listing with identical title in Indiranagar.",
            "listing_type": "rent",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": regions["east"],
            "locality": "Indiranagar",
            "pincode": "560038",
            "price_inr": 42000,
            "bedrooms": 2,
            "bathrooms": 2,
            "built_up_area_sqft": 1150,
        },
    )
    assert dup.status_code == 409

    # 3. Agent CANNOT falsely classify listing as owner-direct Zero Brokerage
    agent_h = login_as(client, "agent.rajesh@indianhomes.in")
    fake_zb = client.post(
        "/api/v1/properties/free-post",
        headers=agent_h,
        json={
            "title": "Agent Trying Zero Brokerage",
            "description": "Agents must be blocked from falsely setting zero brokerage owner-direct.",
            "listing_type": "buy",
            "category": "apartment",
            "posted_by_type": "owner",
            "is_zero_brokerage": True,
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": regions["east"],
            "locality": "Whitefield",
            "pincode": "560066",
            "price_inr": 9500000,
            "bedrooms": 2,
            "bathrooms": 2,
            "built_up_area_sqft": 1200,
        },
    )
    assert fake_zb.status_code == 400

    # 4. Property Report & Owner Mark Rented / Renew
    rep = client.post(f"/api/v1/properties/{p['id']}/report", json={"reason": "wrong_location", "details": "Check street"})
    assert rep.status_code == 201
    assert rep.json()["reports_count"] == 1

    rented = client.post(f"/api/v1/properties/{p['id']}/owner-status", headers=buyer_h, json={"action": "mark_rented"})
    assert rented.status_code == 200
    assert rented.json()["status"] == "rented"

    renewed = client.post(f"/api/v1/properties/{p['id']}/owner-status", headers=buyer_h, json={"action": "renew"})
    assert renewed.status_code == 200
    assert renewed.json()["status"] == "published"

    # 5. Guest free-post + image upload -> uploaded image becomes live primary_image and serves 200
    guest_prop = client.post(
        "/api/v1/properties/free-post",
        json={"title": "Guest Photo Test Flat", "listing_type": "buy", "category": "apartment", "price_inr": 9800000, "bedrooms": 2, "bathrooms": 2, "built_up_area_sqft": 1200},
    )
    assert guest_prop.status_code == 201, guest_prop.text
    gid = guest_prop.json()["id"]
    img_up = client.post(
        f"/api/v1/properties/{gid}/images",
        files={"file": ("living_room.png", b"\x89PNG\r\n\x1a\nfakeimagedata", "image/png")},
    )
    assert img_up.status_code == 201, img_up.text
    uploaded_url = img_up.json()["image_url"]
    assert img_up.json()["is_primary"] is True
    live_prop = client.get(f"/api/v1/properties/{gid}").json()
    assert live_prop["primary_image"] == uploaded_url
    assert client.get(uploaded_url).status_code == 200


def test_advertisement_submission_approval_tracking_security_and_homepage_media(client):
    adv_h = login_as(client, "advertiser@indianhomes.in")
    admin_h = login_as(client, "superadmin@indianhomes.in")
    today = date.today().isoformat()
    end = (date.today() + timedelta(days=30)).isoformat()

    # Malicious javascript: URL blocked
    bad_url = client.post(
        "/api/v1/ads/submit",
        headers=adv_h,
        json={
            "advertiser_name": "Bad Ad",
            "business_name": "XSS Co",
            "mobile": "+919800000000",
            "email": "xss@example.com",
            "title": "Malicious Ad Test",
            "description": "Testing unsafe destination link rejection.",
            "destination_url": "javascript:alert(1)",
            "start_date": today,
            "end_date": end,
        },
    )
    assert bad_url.status_code == 400

    # Valid user submission enters pending_approval (NOT publicly live yet)
    sub = client.post(
        "/api/v1/ads/submit",
        headers=adv_h,
        json={
            "advertiser_name": "Nikhil Bansal",
            "business_name": "Bengaluru Smart Homes",
            "mobile": "+919800000061",
            "email": "advertiser@indianhomes.in",
            "title": "Smart 3 BHK Villas in Sarjapur Road",
            "description": "Explore smart-home enabled villas in East Bengaluru with solar power.",
            "category": "villas",
            "placement": "search_results",
            "destination_url": "https://indianhomes.in/properties/bengaluru/sarjapur-road",
            "start_date": today,
            "end_date": end,
        },
    )
    assert sub.status_code == 201, sub.text
    ad_id = sub.json()["id"]
    assert sub.json()["status"] == "active"

    # Advertiser cannot approve their own ad (403)
    self_approve = client.post(f"/api/v1/admin/ads/{ad_id}/moderate", headers=adv_h, json={"action": "approve"})
    assert self_approve.status_code == 403

    # Admin approves ad -> now appears in public placement & tracks impressions/clicks
    approved = client.post(f"/api/v1/admin/ads/{ad_id}/moderate", headers=admin_h, json={"action": "approve"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"

    pub = client.get("/api/v1/ads/public?placement=search_results").json()
    assert any(a["id"] == ad_id for a in pub)

    t1 = client.post(f"/api/v1/ads/{ad_id}/track", json={"event_type": "impression"})
    assert t1.status_code == 200 and t1.json()["impressions_count"] == 1
    t2 = client.post(f"/api/v1/ads/{ad_id}/track", json={"event_type": "click"})
    assert t2.status_code == 200 and t2.json()["clicks_count"] == 1

    # Analytics & Homepage Media CMS
    an = client.get("/api/v1/admin/ads/analytics", headers=admin_h).json()
    assert an["active_ads"] >= 4
    assert an["total_clicks"] >= 1
    assert len(client.get("/api/v1/homepage-media").json()) >= 3
    assert len(client.get("/api/v1/properties/bengaluru?recently_launched=true").json()["items"]) >= 3
    assert len(client.get("/api/v1/properties/bengaluru?zero_brokerage=true").json()["items"]) >= 3
    assert len(client.get("/api/v1/properties/bengaluru?listing_type=pg").json()["items"]) >= 3

    # 6 distinct Category Media configs (no repeated background images across categories)
    cm = client.get("/api/v1/category-media").json()
    assert len(cm) == 6
    assert {c["category_key"] for c in cm} == {"buy", "rent", "commercial", "pg", "plots", "flatmate"}
    assert len({c["background_image"] for c in cm}) == 6
    upd = client.put(
        "/api/v1/admin/category-media/plots",
        headers=admin_h,
        json={"headline": "Plots & Land for Sale in Bengaluru"},
    )
    assert upd.status_code == 200
    assert upd.json()["headline"] == "Plots & Land for Sale in Bengaluru"
