from datetime import date, timedelta
from tests.conftest import login_as, register_verified_user, login_with_otp


def test_health_and_seeded_30_demo_properties(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"

    props = client.get("/api/v1/properties?page_size=50")
    assert props.status_code == 200
    data = props.json()
    assert data["total"] >= 30
    # Verify every seeded demo property has >= 3 images and is NOT marked verified
    for item in data["items"]:
        if item["is_demo"]:
            assert item["is_verified"] is False
            assert len(item["images"]) >= 3


def test_public_locations_agents_builders_testimonials(client):
    # Active states = Karnataka only; active cities = Bengaluru only
    states = client.get("/api/v1/locations/states").json()
    assert len(states) == 1 and states[0]["name"] == "Karnataka"
    cities = client.get("/api/v1/locations/cities").json()
    assert len(cities) == 1 and cities[0]["name"] == "Bengaluru"
    assert len(client.get("/api/v1/locations/bengaluru/localities").json()) >= 100
    assert len(client.get("/api/v1/amenities").json()) >= 10
    assert len(client.get("/api/v1/agents").json()) >= 4
    assert len(client.get("/api/v1/builders").json()) >= 4
    assert len(client.get("/api/v1/testimonials").json()) >= 3
    assert len(client.get("/api/v1/banners").json()) >= 1


def test_auth_register_login_refresh_profile_logout(client):
    register_verified_user(
        client,
        email="newbuyer@example.com",
        full_name="Test Buyer",
        phone="+91-9899999999",
        password="StrongPassword@123",
        role="buyer",
    )
    tokens = login_with_otp(client, identifier="newbuyer@example.com", password="StrongPassword@123")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Prevent public admin registration
    bad_role = client.post(
        "/api/v1/otp/send",
        json={
            "purpose": "register",
            "email": "hacker@example.com",
            "full_name": "Bad Actor",
            "mobile": "9899999998",
            "role": "super_admin",
            "terms_accepted": True,
        },
    )
    assert bad_role.status_code == 400

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "newbuyer@example.com"

    upd = client.put("/api/v1/auth/me", headers=headers, json={"city": "Pune", "preferred_cities": "Pune, Mumbai"})
    assert upd.status_code == 200

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    new_refresh = ref.json()["refresh_token"]

    out = client.post("/api/v1/auth/logout", headers=headers, json={"refresh_token": new_refresh})
    assert out.status_code == 200

    # Retired password reset endpoint returns 410 Gone
    pr = client.post("/api/v1/auth/password-reset/request", json={"email": "newbuyer@example.com"})
    assert pr.status_code == 410


def test_property_search_filters_and_crud_and_moderation(client):
    # Filter by city & listing type & price
    res = client.get("/api/v1/properties?city=Bengaluru&listing_type=buy&min_price=10000000&sort_by=price_desc")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 3
    assert all(p["city_name"] == "Bengaluru" for p in items)
    assert items[0]["price_inr"] >= items[-1]["price_inr"]

    # Detail by slug
    slug = items[0]["slug"]
    detail = client.get(f"/api/v1/properties/{slug}")
    assert detail.status_code == 200
    assert "similar_properties" in detail.json()

    # Owner creates a new property (defaults to pending_approval)
    owner_h = login_as(client, "owner@indianhomes.in")
    create = client.post(
        "/api/v1/properties",
        headers=owner_h,
        json={
            "title": "Modern 3 BHK Lakeview Apartment",
            "description": "Spacious 3 BHK apartment overlooking Bellandur Lake with clubhouse and power backup.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "locality": "Bellandur",
            "pincode": "560103",
            "price_inr": 14500000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1750,
            "amenity_names": ["Swimming Pool", "24x7 Security"],
        },
    )
    assert create.status_code == 201, create.text
    prop_id = create.json()["id"]
    assert create.json()["status"] == "published"
    assert create.json()["is_verified"] is False

    # Owner cannot moderate
    forbidden = client.post(f"/api/v1/properties/{prop_id}/moderate", headers=owner_h, json={"action": "approve"})
    assert forbidden.status_code == 403

    # Admin approves and verifies non-demo listing
    admin_h = login_as(client, "admin@indianhomes.in")
    approved = client.post(f"/api/v1/properties/{prop_id}/moderate", headers=admin_h, json={"action": "verify"})
    assert approved.status_code == 200
    assert approved.json()["is_verified"] is True

    # Owner updates and deletes
    upd = client.put(f"/api/v1/properties/{prop_id}", headers=owner_h, json={"price_inr": 14900000})
    assert upd.status_code == 200
    assert upd.json()["price_inr"] == 14900000.0

    # Wishlist & Compare & Review
    buyer_h = login_as(client, "buyer@indianhomes.in")
    assert client.post(f"/api/v1/wishlist/{prop_id}", headers=buyer_h).json()["wishlisted"] is True
    assert len(client.get("/api/v1/wishlist", headers=buyer_h).json()) >= 1
    assert client.post(f"/api/v1/compare/{prop_id}", headers=buyer_h).json()["compared"] is True
    assert len(client.get("/api/v1/compare", headers=buyer_h).json()) >= 1
    rev = client.post("/api/v1/reviews", headers=buyer_h, json={"property_id": prop_id, "rating": 5, "comment": "Excellent lake view and ventilation!"})
    assert rev.status_code == 201

    deleted = client.delete(f"/api/v1/properties/{prop_id}", headers=owner_h)
    assert deleted.status_code == 200


def test_crm_enquiries_leads_and_site_visit_conflict_prevention(client):
    props = client.get("/api/v1/properties?page_size=2").json()["items"]
    prop_id = props[0]["id"]

    # Public enquiry auto-creates a CRM lead
    enq = client.post(
        "/api/v1/enquiries",
        json={
            "property_id": prop_id,
            "name": "Kiran Patel",
            "email": "kiran@example.com",
            "phone": "+91-9876501234",
            "message": "Please share brochure and site visit availability.",
        },
    )
    assert enq.status_code == 201
    lead_id = enq.json()["lead_id"]

    # Buyer cannot access CRM endpoints
    buyer_h = login_as(client, "buyer@indianhomes.in")
    assert client.get("/api/v1/crm/leads", headers=buyer_h).status_code == 403

    # Sales Manager accesses CRM, updates lead, logs activity
    sales_h = login_as(client, "sales@indianhomes.in")
    assert client.get("/api/v1/crm/leads", headers=sales_h).status_code == 200
    assert client.get("/api/v1/crm/stats", headers=sales_h).status_code == 200
    upd = client.put(f"/api/v1/crm/leads/{lead_id}", headers=sales_h, json={"status": "interested", "priority": "urgent"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "interested"
    act = client.post(f"/api/v1/crm/leads/{lead_id}/activities", headers=sales_h, json={"activity_type": "call", "content": "Spoke with customer"})
    assert act.status_code == 201

    # Site visit booking + conflict prevention
    visit_date = (date.today() + timedelta(days=10)).isoformat()
    v1 = client.post(
        "/api/v1/site-visits",
        headers=buyer_h,
        json={
            "property_id": prop_id,
            "visitor_name": "Rohan Verma",
            "visitor_email": "buyer@indianhomes.in",
            "visitor_phone": "+91-9800000041",
            "visit_date": visit_date,
            "time_slot": "10:00-11:00",
        },
    )
    assert v1.status_code == 201
    visit_id = v1.json()["id"]

    # Duplicate slot must return 409 Conflict
    v_dup = client.post(
        "/api/v1/site-visits",
        headers=buyer_h,
        json={
            "property_id": prop_id,
            "visitor_name": "Another Visitor",
            "visitor_email": "other@example.com",
            "visitor_phone": "+91-9800000099",
            "visit_date": visit_date,
            "time_slot": "10:00-11:00",
        },
    )
    assert v_dup.status_code == 409

    # Confirm visit
    conf = client.put(f"/api/v1/site-visits/{visit_id}", headers=sales_h, json={"status": "confirmed"})
    assert conf.status_code == 200


def test_booking_payment_verification_refund_and_rentals_documents_admin(client):
    buyer_h = login_as(client, "buyer@indianhomes.in")
    admin_h = login_as(client, "superadmin@indianhomes.in")
    props = client.get("/api/v1/properties?listing_type=buy&page_size=5").json()["items"]
    prop_id = props[3]["id"]

    # Booking request must NOT auto-mark property as sold
    bk = client.post(
        "/api/v1/bookings",
        headers=buyer_h,
        json={
            "property_id": prop_id,
            "customer_name": "Rohan Verma",
            "customer_email": "buyer@indianhomes.in",
            "customer_phone": "+91-9800000041",
            "booking_amount_inr": 200000,
        },
    )
    assert bk.status_code == 201
    booking_id = bk.json()["id"]
    assert client.get(f"/api/v1/properties/{prop_id}").json()["status"] != "sold"

    # Payment order + invalid signature rejection + valid HMAC signature verification
    order = client.post(
        "/api/v1/payments/create-order",
        headers=buyer_h,
        json={"booking_id": booking_id, "payment_category": "booking", "amount_inr": 200000, "payment_method": "upi"},
    )
    assert order.status_code == 201
    odata = order.json()

    bad_sig = client.post(
        "/api/v1/payments/verify",
        headers=buyer_h,
        json={
            "payment_id": odata["payment_id"],
            "provider_order_id": odata["provider_order_id"],
            "provider_payment_id": "pay_fake",
            "signature": "invalid_signature",
        },
    )
    assert bad_sig.status_code == 400

    good_sig = client.post(
        "/api/v1/payments/verify",
        headers=buyer_h,
        json={
            "payment_id": odata["payment_id"],
            "provider_order_id": odata["provider_order_id"],
            "provider_payment_id": odata["test_checkout_hint"]["provider_payment_id"],
            "signature": odata["test_checkout_hint"]["signature"],
        },
    )
    assert good_sig.status_code == 200
    assert good_sig.json()["status"] == "successful"

    # Partial refund by admin
    ref = client.post(
        f"/api/v1/payments/{odata['payment_id']}/refund",
        headers=admin_h,
        json={"refund_amount_inr": 50000, "reason": "Adjustment"},
    )
    assert ref.status_code == 200
    assert ref.json()["status"] == "partially_refunded"

    # Finance summary
    fin = client.get("/api/v1/finance/summary", headers=admin_h)
    assert fin.status_code == 200
    assert fin.json()["total_revenue_inr"] > 0

    # Rentals & Maintenance
    tenant_h = login_as(client, "tenant@indianhomes.in")
    agreements = client.get("/api/v1/rentals/agreements", headers=tenant_h).json()
    assert len(agreements) >= 1
    m_req = client.post(
        "/api/v1/rentals/maintenance",
        headers=tenant_h,
        json={"rental_agreement_id": agreements[0]["id"], "title": "Plumbing check", "description": "Kitchen tap leak", "priority": "high"},
    )
    assert m_req.status_code == 201

    # Document Upload, Download, Reject invalid mime, Admin verify
    bad_file = client.post(
        "/api/v1/documents/upload",
        headers=buyer_h,
        files={"file": ("evil.exe", b"MZ...", "application/x-msdownload")},
        data={"title": "Bad", "category": "identity_kyc"},
    )
    assert bad_file.status_code == 400

    good_file = client.post(
        "/api/v1/documents/upload",
        headers=buyer_h,
        files={"file": ("kyc.txt", b"Sample KYC verification document", "text/plain")},
        data={"title": "Buyer KYC", "category": "identity_kyc"},
    )
    assert good_file.status_code == 201
    doc_id = good_file.json()["id"]
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=buyer_h).status_code == 200
    assert client.post(f"/api/v1/documents/{doc_id}/verify?action=verified", headers=admin_h).status_code == 200

    # Notifications
    notifs = client.get("/api/v1/notifications", headers=buyer_h)
    assert notifs.status_code == 200
    assert client.post("/api/v1/notifications/read-all", headers=buyer_h).status_code == 200

    # Admin Analytics & RBAC Enforcement
    assert client.get("/api/v1/admin/dashboard", headers=buyer_h).status_code == 403
    dash = client.get("/api/v1/admin/dashboard", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_properties"] >= 75
    assert len(dash.json()["charts"]["properties_by_region"]) == 5
    assert client.get("/api/v1/admin/users", headers=admin_h).status_code == 200
    assert client.get("/api/v1/admin/audit-logs", headers=admin_h).status_code == 200
    assert client.get("/api/v1/admin/settings", headers=admin_h).status_code == 200
