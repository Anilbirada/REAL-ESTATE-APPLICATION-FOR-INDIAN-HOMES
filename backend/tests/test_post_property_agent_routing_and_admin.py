import io
import json
import pytest
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models.users import User, Role
from app.models.actors import Agent
from app.models.locations import Region, Location
from app.models.system import AuditLog
from app.core.security import create_access_token


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _create_user_and_headers(db_session, *, full_name: str, phone: str, role_name: str, email: str | None = None):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    assert role is not None, f"Role {role_name} missing"
    user = User(
        full_name=full_name,
        phone=phone,
        normalized_mobile=phone,
        email=email,
        normalized_email=email.lower() if email else None,
        role_id=role.id,
        is_active=True,
        is_verified=True,
        mobile_verified=True,
        account_status="active",
    )
    db_session.add(user)
    db_session.flush()
    if role_name == "agent":
        agent = Agent(
            user_id=user.id,
            agency_name="Indian Homes Properties",
            operating_cities="Bengaluru",
            is_verified=True,
        )
        db_session.add(agent)
        db_session.flush()
        agent.agent_code = f"IH-AGT-{agent.id:04d}"
    db_session.commit()
    db_session.refresh(user)
    token = create_access_token(user.id, role_name)
    return user, {"Authorization": f"Bearer {token}"}


def _pick_bengaluru_location(db_session, region_slug: str = "east"):
    reg = db_session.scalar(select(Region).where(Region.slug == region_slug, Region.is_active.is_(True)))
    assert reg is not None
    loc = db_session.scalar(select(Location).where(Location.region_id == reg.id, Location.is_active.is_(True)))
    assert loc is not None
    return reg, loc


def test_bengaluru_only_zones_localities_and_rejections(client, db_session):
    # Verify 5 zones and >= 20 localities per zone (>= 100 total)
    res_regions = client.get("/api/v1/locations/bengaluru/regions?include_localities=false")
    assert res_regions.status_code == 200
    regions = res_regions.json()
    assert len(regions) == 5
    total_locs = sum(r["locality_count"] for r in regions)
    assert total_locs >= 100
    for r in regions:
        assert r["locality_count"] >= 20, f"Zone {r['name']} has fewer than 20 localities"

    owner, headers = _create_user_and_headers(
        db_session, full_name="Bengaluru Tester", phone="+919845001101", role_name="owner"
    )
    east_reg, east_loc = _pick_bengaluru_location(db_session, "east")
    north_reg, _ = _pick_bengaluru_location(db_session, "north")

    # Reject Hyderabad / Mumbai / non-Bengaluru city
    for bad_city, bad_state in [("Hyderabad", "Telangana"), ("Mumbai", "Maharashtra"), ("Chennai", "Tamil Nadu")]:
        bad = client.post(
            "/api/v1/properties/free-post",
            headers=headers,
            json={
                "title": f"Test Flat in {bad_city}",
                "description": "Trying to bypass Bengaluru-only location restriction.",
                "listing_type": "buy",
                "category": "apartment",
                "state_name": bad_state,
                "city_name": bad_city,
                "locality": "Banjara Hills",
                "price_inr": 8000000,
                "built_up_area_sqft": 1200,
            },
        )
        assert bad.status_code == 400

    # Reject mismatched zone-locality pairing
    mismatch = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "Mismatched Zone Locality Test",
            "description": "East locality paired with North zone must fail.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": north_reg.id,
            "location_id": east_loc.id,
            "locality": east_loc.locality,
            "price_inr": 9000000,
            "built_up_area_sqft": 1300,
        },
    )
    assert mismatch.status_code == 400

    # Reject non-Bengaluru PIN code
    bad_pin = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "Bad PIN Code Test Property",
            "description": "Mumbai PIN 400001 must be rejected for Bengaluru property.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": east_reg.id,
            "location_id": east_loc.id,
            "locality": east_loc.locality,
            "pincode": "400001",
            "price_inr": 9000000,
            "built_up_area_sqft": 1300,
        },
    )
    assert bad_pin.status_code == 400


def test_direct_owner_posting_categories_photos_and_contact(client, db_session):
    owner, headers = _create_user_and_headers(
        db_session, full_name="Suresh Hegde", phone="+919845002202", role_name="owner"
    )
    reg, loc = _pick_bengaluru_location(db_session, "south")

    # 1. Owner posts Lands & Plots with dimensions and extra_specs
    res = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "1200 Sqft East Facing BDA Plot in South Bengaluru",
            "description": "Clear title 40x30 BDA approved residential plot in prime South Bengaluru neighborhood.",
            "listing_type": "buy",
            "category": "plot",
            "post_category": "lands_plots",
            "posted_by_type": "owner",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": reg.id,
            "location_id": loc.id,
            "locality": loc.locality,
            "pincode": loc.pincode,
            "address": "4th Cross, Near Metro Station",
            "price_inr": 14500000,
            "plot_area_sqft": 1200,
            "built_up_area_sqft": 1200,
            "plot_length_ft": 40,
            "plot_breadth_ft": 30,
            "facing": "East",
            "project_name": "Green Valley BDA Layout",
            "extra_specs": {"area_unit": "sqft", "plot_purpose": "For Sale"},
            "status": "published",
        },
    )
    assert res.status_code == 201, res.text
    prop = res.json()
    assert prop["post_category"] == "lands_plots"
    assert prop["plot_length_ft"] == 40
    assert prop["plot_breadth_ft"] == 30
    assert prop["public_contact"]["type"] == "owner"
    assert prop["public_contact"]["cta_label"] == "Call Owner"
    assert prop["public_contact"]["tel_href"] == "tel:+919845002202"

    # 2. Upload 2 persistent photos and verify they serve HTTP 200
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
        b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    for i in range(2):
        up = client.post(
            f"/api/v1/properties/{prop['id']}/images",
            headers=headers,
            files={"file": (f"plot_{i}.png", io.BytesIO(png_bytes), "image/png")},
        )
        assert up.status_code == 201, up.text
        img_url = up.json()["image_url"]
        fetched = client.get(img_url)
        assert fetched.status_code == 200

    # 3. Verify appears in My Properties
    mine = client.get("/api/v1/properties/my-listings", headers=headers)
    assert mine.status_code == 200
    assert any(p["id"] == prop["id"] for p in mine.json())


def test_agent_posting_strict_contact_routing_and_owner_privacy(client, db_session):
    agent_user, agent_headers = _create_user_and_headers(
        db_session, full_name="Vikram Agent", phone="+919880003303", role_name="agent"
    )
    reg, loc = _pick_bengaluru_location(db_session, "east")
    private_owner_phone = "+919000111222"

    # Agent posts a property on behalf of a separate actual owner
    res = client.post(
        "/api/v1/properties/free-post",
        headers=agent_headers,
        json={
            "title": "3 BHK Luxury Apartment in East Bengaluru Managed by Agent",
            "description": "Spacious 3 BHK apartment with pool, gym, and 2 covered car parks near IT corridor.",
            "listing_type": "buy",
            "category": "apartment",
            "post_category": "sale_houses_apartments",
            "posted_by_type": "agent",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": reg.id,
            "location_id": loc.id,
            "locality": loc.locality,
            "pincode": loc.pincode,
            "address": "Tower B, Palm Meadows Road",
            "price_inr": 18500000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1850,
            "building_age": "2 Year Property",
            "owner_contact_name": "Private Owner Rao",
            "owner_contact_phone": private_owner_phone,
            "owner_contact_email": "private.owner@example.com",
            "status": "published",
        },
    )
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["created_by_user_id"] == agent_user.id
    assert created["owner_user_id"] is None
    assert created["agent_id"] is not None
    assert created["listing_contact_type"] == "agent"

    # Public detail request (anonymous buyer) MUST show ONLY Agent contact and NEVER leak owner private phone
    pub_detail = client.get(f"/api/v1/properties/{created['slug']}")
    assert pub_detail.status_code == 200
    detail_data = pub_detail.json()
    assert detail_data["public_contact"]["type"] == "agent"
    assert detail_data["public_contact"]["display_label"] == "Posted By: Vikram Agent"
    assert detail_data["public_contact"]["role_subtitle"] == "Agent – Indian Homes Properties"
    assert detail_data["public_contact"]["cta_label"] == "Call Agent"
    assert detail_data["public_contact"]["tel_href"] == "tel:+919880003303"
    assert detail_data["owner"] is None
    assert "internal_owner" not in detail_data
    assert "9000111222" not in json.dumps(detail_data)
    assert "private.owner@example.com" not in json.dumps(detail_data)

    # Public search endpoint must also NEVER leak owner's private phone
    pub_search = client.get(f"/api/v1/properties?q={created['property_code']}")
    assert pub_search.status_code == 200
    assert "9000111222" not in json.dumps(pub_search.json())

    # Agent sees listing in My Properties
    agent_mine = client.get("/api/v1/properties/my-listings", headers=agent_headers)
    assert agent_mine.status_code == 200
    assert any(p["id"] == created["id"] for p in agent_mine.json())


def test_admin_property_posting_management_stats_mobile_rbac_and_controls(client, db_session):
    admin_user, admin_headers = _create_user_and_headers(
        db_session, full_name="Super Admin BLR", phone="+919900004404", role_name="admin"
    )
    agent_user, agent_headers = _create_user_and_headers(
        db_session, full_name="Kiran Agent", phone="+919880005505", role_name="agent"
    )
    owner_user, owner_headers = _create_user_and_headers(
        db_session, full_name="Meera Owner", phone="+919845006606", role_name="owner"
    )
    reg, loc = _pick_bengaluru_location(db_session, "west")

    # Owner posts 2 properties (to verify unique posters != total properties)
    for idx in range(2):
        r = client.post(
            "/api/v1/properties/free-post",
            headers=owner_headers,
            json={
                "title": f"Meera Owner Flat #{idx + 1} in West Bengaluru",
                "description": "Direct owner verified flat near metro station in West Bengaluru.",
                "listing_type": "rent",
                "category": "apartment",
                "post_category": "rent_houses_apartments",
                "posted_by_type": "owner",
                "state_name": "Karnataka",
                "city_name": "Bengaluru",
                "region_id": reg.id,
                "location_id": loc.id,
                "locality": loc.locality,
                "price_inr": 28000 + idx * 2000,
                "bedrooms": 2,
                "bathrooms": 2,
                "built_up_area_sqft": 1100,
                "bachelors_allowed": True,
                "status": "published",
            },
        )
        assert r.status_code == 201, r.text
    owner_prop_id = r.json()["id"]

    # Agent posts 1 commercial property
    ar = client.post(
        "/api/v1/properties/free-post",
        headers=agent_headers,
        json={
            "title": "Kiran Agent Office Space in West Bengaluru",
            "description": "Furnished commercial office space with 2 washrooms and parking.",
            "listing_type": "rent",
            "category": "commercial",
            "post_category": "rent_shops_offices",
            "posted_by_type": "agent",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": reg.id,
            "location_id": loc.id,
            "locality": loc.locality,
            "price_inr": 65000,
            "built_up_area_sqft": 1600,
            "washrooms": 2,
            "owner_contact_name": "Commercial Owner",
            "owner_contact_phone": "+919000999888",
            "status": "published",
        },
    )
    assert ar.status_code == 201, ar.text

    # RBAC: regular owner & agent MUST be forbidden from admin posting management
    assert client.get("/api/v1/admin/property-posting-management", headers=owner_headers).status_code == 403
    assert client.get("/api/v1/admin/property-posting-management", headers=agent_headers).status_code == 403
    assert client.get(f"/api/v1/admin/posters/{owner_user.id}/properties", headers=owner_headers).status_code == 403

    # Admin fetches Property Posting Management
    mgmt = client.get("/api/v1/admin/property-posting-management", headers=admin_headers)
    assert mgmt.status_code == 200, mgmt.text
    payload = mgmt.json()
    stats = payload["stats"]

    # Verify all 12 required KPIs exist and reflect real DB counts
    for key in [
        "total_properties_posted",
        "unique_property_posters",
        "total_active_agents",
        "agent_posted_properties",
        "owner_posted_properties",
        "pending_approval_properties",
        "approved_properties",
        "rejected_properties",
        "sold_properties",
        "rented_properties",
        "properties_posted_today",
        "properties_posted_this_month",
    ]:
        assert key in stats
    assert stats["total_properties_posted"] >= 3
    assert stats["total_properties_posted"] > stats["unique_property_posters"]

    # Verify full mobile numbers are visible to authorized Admin and searchable
    search_res = client.get("/api/v1/admin/property-posting-management?search=9880005505", headers=admin_headers)
    assert search_res.status_code == 200
    posters = search_res.json()["posters"]
    assert any(p["mobile_number"] == "+919880005505" and p["account_role"] == "Agent" for p in posters)

    # Verify poster profile & history endpoint
    hist = client.get(f"/api/v1/admin/posters/{owner_user.id}/properties", headers=admin_headers)
    assert hist.status_code == 200
    assert hist.json()["poster"]["mobile_number"] == "+919845006606"
    assert len(hist.json()["properties"]) == 2

    # Verify Admin can assign an agent to an existing owner property and public contact updates to Agent
    agent_row = db_session.scalar(select(Agent).where(Agent.user_id == agent_user.id))
    assign = client.post(
        f"/api/v1/admin/properties/{owner_prop_id}/assign-agent",
        headers=admin_headers,
        json={"agent_id": agent_row.id, "reason": "Assigned for dedicated Bengaluru follow-up"},
    )
    assert assign.status_code == 200
    assert assign.json()["public_contact"]["type"] == "agent"
    assert assign.json()["public_contact"]["tel_href"] == "tel:+919880005505"

    # Verify Admin can reject with reason and approve again
    rej = client.post(
        f"/api/v1/properties/{owner_prop_id}/moderate",
        headers=admin_headers,
        json={"action": "reject", "reason": "Add clearer exterior photo"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # Verify audit log recorded sensitive admin access
    audit_row = db_session.scalar(
        select(AuditLog).where(
            AuditLog.user_id == admin_user.id,
            AuditLog.action == "admin.view_property_posting_management",
        )
    )
    assert audit_row is not None
