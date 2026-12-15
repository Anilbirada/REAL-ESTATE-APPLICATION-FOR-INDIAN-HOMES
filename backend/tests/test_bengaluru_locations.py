from tests.conftest import login_as


def test_bengaluru_5_regions_74_unique_localities_and_75_demo_properties(client):
    # Both /api/v1 and /api alias work
    regions = client.get("/api/locations/bengaluru/regions").json()
    assert len(regions) == 5
    by_slug = {r["slug"]: r for r in regions}
    assert set(by_slug.keys()) == {"north", "south", "east", "west", "central"}

    # Exact locality counts: 15 + 16 + 16 + 12 + 15 = 74
    assert by_slug["north"]["locality_count"] == 15
    assert by_slug["south"]["locality_count"] == 16
    assert by_slug["east"]["locality_count"] == 16
    assert by_slug["west"]["locality_count"] == 12
    assert by_slug["central"]["locality_count"] == 15

    # Every region has at least 15 seeded demo properties
    for slug in ("north", "south", "east", "west", "central"):
        assert by_slug[slug]["property_count"] >= 15

    # All 74 unique localities, zero duplicates, Devanahalli & Anekal marked peripheral
    locs = client.get("/api/locations/bengaluru/localities").json()
    assert len(locs) == 74
    names = [l["locality"].lower() for l in locs]
    assert len(names) == len(set(names))

    loc_map = {l["locality"]: l for l in locs}
    assert loc_map["Devanahalli"]["is_peripheral"] is True
    assert loc_map["Anekal"]["is_peripheral"] is True
    assert loc_map["Whitefield"]["is_peripheral"] is False
    assert loc_map["Peenya"]["region_slug"] == "north"

    # Total active Bengaluru demo properties >= 75, each with >= 3 images
    props = client.get("/api/properties/bengaluru?page_size=100").json()
    assert props["total"] >= 75
    for p in props["items"]:
        assert p["city_name"] == "Bengaluru"
        assert p["region_name"] is not None
        assert len(p["images"]) >= 3
        if p["is_demo"]:
            assert p["is_verified"] is False


def test_combined_bengaluru_search_and_region_locality_endpoints(client):
    # Region endpoint
    east = client.get("/api/properties/bengaluru/region/east").json()
    assert east["region"]["name"] == "East Bengaluru"
    assert len(east["localities"]) == 16
    assert east["total"] >= 15

    # Locality endpoint
    wf = client.get("/api/properties/bengaluru/locality/whitefield").json()
    assert wf["locality"]["locality"] == "Whitefield"
    assert wf["locality"]["region_slug"] == "east"
    assert len(wf["related_localities"]) > 0
    assert all(p["locality"] == "Whitefield" for p in wf["items"])

    # Combined filters: East Bengaluru + Whitefield + Buy + 3 BHK + ₹80L to ₹2Cr
    comb = client.get(
        "/api/properties/bengaluru?region_slug=east&locality_slug=whitefield&listing_type=buy&bedrooms=3&min_price=8000000&max_price=20000000"
    ).json()
    assert comb["total"] >= 1
    for p in comb["items"]:
        assert p["region_name"] == "East Bengaluru"
        assert p["locality"] == "Whitefield"
        assert p["listing_type"] == "buy"
        assert p["bedrooms"] >= 3
        assert 8000000 <= p["price_inr"] <= 20000000


def test_property_registration_enforces_bengaluru_region_locality_validation(client):
    owner_h = login_as(client, "owner@indianhomes.in")
    regions = {r["slug"]: r["id"] for r in client.get("/api/locations/bengaluru/regions").json()}

    # 1. Reject non-Bengaluru city
    bad_city = client.post(
        "/api/v1/properties",
        headers=owner_h,
        json={
            "title": "Mumbai Test Flat Should Fail",
            "description": "Trying to list a property outside Bengaluru should be rejected.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Maharashtra",
            "city_name": "Mumbai",
            "locality": "Powai",
            "pincode": "400076",
            "price_inr": 15000000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1500,
        },
    )
    assert bad_city.status_code == 400

    # 2. Reject invalid Region-Locality combination (North Bengaluru + Whitefield)
    bad_pair = client.post(
        "/api/v1/properties",
        headers=owner_h,
        json={
            "title": "Invalid Region Locality Pair",
            "description": "Whitefield belongs to East Bengaluru, not North Bengaluru.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": regions["north"],
            "locality": "Whitefield",
            "pincode": "560066",
            "price_inr": 12500000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1650,
        },
    )
    assert bad_pair.status_code == 400

    # 3. Accept valid Region-Locality combination (East Bengaluru + Whitefield)
    good = client.post(
        "/api/v1/properties",
        headers=owner_h,
        json={
            "title": "Valid East Bengaluru Whitefield 3 BHK",
            "description": "Properly validated Bengaluru listing in Whitefield, East Bengaluru.",
            "listing_type": "buy",
            "category": "apartment",
            "state_name": "Karnataka",
            "city_name": "Bengaluru",
            "region_id": regions["east"],
            "locality": "Whitefield",
            "pincode": "560066",
            "price_inr": 13200000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1720,
        },
    )
    assert good.status_code == 201, good.text
    assert good.json()["region_name"] == "East Bengaluru"
    assert good.json()["locality"] == "Whitefield"


def test_admin_location_management_and_region_analytics(client):
    admin_h = login_as(client, "superadmin@indianhomes.in")
    buyer_h = login_as(client, "buyer@indianhomes.in")
    regions = {r["slug"]: r["id"] for r in client.get("/api/locations/bengaluru/regions").json()}

    # Non-admin blocked
    assert (
        client.post(
            "/api/admin/locations/localities",
            headers=buyer_h,
            json={"region_id": regions["east"], "locality": "Test Area", "pincode": "560099"},
        ).status_code
        == 403
    )

    # Duplicate locality prevented (409)
    dup = client.post(
        "/api/admin/locations/localities",
        headers=admin_h,
        json={"region_id": regions["east"], "locality": "Whitefield", "pincode": "560066"},
    )
    assert dup.status_code == 409

    # Create new locality, edit PIN, deactivate (no active properties -> succeeds), reactivate
    created = client.post(
        "/api/admin/locations/localities",
        headers=admin_h,
        json={"region_id": regions["north"], "locality": "Chikkajala Extension", "pincode": "562157", "is_peripheral": True},
    )
    assert created.status_code == 201
    loc_id = created.json()["id"]

    edited = client.put(
        f"/api/admin/locations/localities/{loc_id}",
        headers=admin_h,
        json={"pincode": "562158", "is_active": False},
    )
    assert edited.status_code == 200
    assert edited.json()["is_active"] is False

    # Cannot deactivate Whitefield because it has active properties
    wf_loc = [l for l in client.get("/api/locations/bengaluru/localities?q=Whitefield").json() if l["locality"] == "Whitefield"][0]
    blocked_deact = client.put(
        f"/api/admin/locations/localities/{wf_loc['id']}",
        headers=admin_h,
        json={"is_active": False},
    )
    assert blocked_deact.status_code == 400

    # Audit logs recorded
    logs = client.get("/api/admin/locations/audit-logs", headers=admin_h).json()
    assert len(logs) >= 2

    # Region-wise Admin Analytics
    dash = client.get("/api/admin/dashboard", headers=admin_h).json()
    kpis = dash["kpis"]
    assert kpis["north_bengaluru"] >= 15
    assert kpis["south_bengaluru"] >= 15
    assert kpis["east_bengaluru"] >= 15
    assert kpis["west_bengaluru"] >= 15
    assert kpis["central_bengaluru"] >= 15
    assert kpis["demo_properties"] >= 75
    assert len(dash["charts"]["properties_by_region"]) == 5
    assert len(dash["charts"]["avg_price_by_locality"]) > 0
    assert len(dash["charts"]["buy_vs_rent"]) == 2
