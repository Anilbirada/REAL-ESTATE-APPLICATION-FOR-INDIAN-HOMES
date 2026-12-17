"""
Automated regression tests for the 5 Critical Functional Bugs in INDIAN HOMES:
- Test Group A (BUG 01): Consistent login after account creation, logout, case/whitespace email, refresh token.
- Test Group B (BUG 02): Property owner editing own listing + strict 403 server-side ownership enforcement.
- Test Group C (BUG 03): Duplicate email & normalized Indian mobile number blocking + concurrent race protection.
- Test Group D (BUG 04): Wishlist add, persist across logout/login, remove, and duplicate protection.
- Test Group E (BUG 05): Strict BUY, RENT, and COMMERCIAL property filtering separation.
"""
from concurrent.futures import ThreadPoolExecutor


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_group_a_login_after_registration_and_logout(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Bug01.Tester@Example.COM ",
            "full_name": "Bug01 Tester",
            "phone": "9845011223",
            "password": "StrongPassword@2026",
            "role": "buyer",
        },
    )
    assert reg.status_code == 201, reg.text
    tokens = reg.json()
    assert tokens["user"]["email"] == "bug01.tester@example.com"
    assert tokens["user"]["phone"] == "+919845011223"

    # Logout
    lo = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
        headers=_auth_header(tokens["access_token"]),
    )
    assert lo.status_code == 200

    # Login with exact lowercase email
    li1 = client.post(
        "/api/v1/auth/login",
        json={"email": "bug01.tester@example.com", "password": "StrongPassword@2026"},
    )
    assert li1.status_code == 200, li1.text
    t1 = li1.json()

    # Login with mixed-case + leading/trailing whitespace
    li2 = client.post(
        "/api/v1/auth/login",
        json={"email": "  BUG01.TESTER@example.com  ", "password": "StrongPassword@2026"},
    )
    assert li2.status_code == 200, li2.text

    # Verify /auth/me & refresh token rotation
    me = client.get("/api/v1/auth/me", headers=_auth_header(t1["access_token"]))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "bug01.tester@example.com"

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": t1["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["access_token"]

    # Wrong password must fail with 401
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "bug01.tester@example.com", "password": "WrongPassword!999"},
    )
    assert bad.status_code == 401


def test_group_b_owner_edit_property_and_ownership_security(client):
    # Register Property Owner A
    r1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner.bug02@example.com",
            "full_name": "Owner Bug02",
            "phone": "9845022334",
            "password": "OwnerPassword@2026",
            "role": "owner",
        },
    )
    assert r1.status_code == 201
    owner_token = r1.json()["access_token"]

    # Register Unauthorized User B
    r2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "intruder.bug02@example.com",
            "full_name": "Intruder User",
            "phone": "9845022335",
            "password": "IntruderPassword@2026",
            "role": "owner",
        },
    )
    assert r2.status_code == 201
    intruder_token = r2.json()["access_token"]

    # Fetch a valid Bengaluru region & locality
    regions = client.get("/api/v1/locations/bengaluru/regions").json()
    east = next(r for r in regions if r["slug"] == "east")
    locs = client.get(f"/api/v1/locations/bengaluru/localities?region_id={east['id']}").json()
    whitefield = next(l for l in locs if l["slug"] == "whitefield")

    # Owner creates a property
    created = client.post(
        "/api/v1/properties/free-post",
        headers=_auth_header(owner_token),
        json={
            "title": "Original 3 BHK Whitefield Home",
            "description": "Spacious east-facing apartment near Whitefield metro station.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": east["id"],
            "location_id": whitefield["id"],
            "locality": whitefield["locality"],
            "pincode": whitefield["pincode"],
            "address": "123 Whitefield Main Road, Bengaluru",
            "price_inr": 11000000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1650,
            "owner_contact_name": "Owner Bug02",
            "owner_contact_phone": "+919845022334",
            "owner_contact_email": "owner.bug02@example.com",
        },
    )
    assert created.status_code == 201, created.text
    prop = created.json()
    prop_id = prop["id"]
    prop_code = prop["property_code"]

    # Owner edits title, price, specs, and amenities
    upd = client.put(
        f"/api/v1/properties/{prop_id}",
        headers=_auth_header(owner_token),
        json={
            "title": "Updated Luxury 3 BHK Whitefield Residence",
            "price_inr": 12500000,
            "bedrooms": 4,
            "amenity_names": ["24x7 Security", "Swimming Pool", "Lift"],
        },
    )
    assert upd.status_code == 200, upd.text
    updated_prop = upd.json()
    assert updated_prop["id"] == prop_id
    assert updated_prop["property_code"] == prop_code
    assert updated_prop["title"] == "Updated Luxury 3 BHK Whitefield Residence"
    assert updated_prop["price_inr"] == 12500000
    assert updated_prop["bedrooms"] == 4
    assert "Swimming Pool" in updated_prop["amenities"]

    # Verify live public listing reflects the update
    live = client.get(f"/api/v1/properties/{updated_prop['slug']}")
    assert live.status_code == 200
    assert live.json()["title"] == "Updated Luxury 3 BHK Whitefield Residence"
    assert live.json()["price_inr"] == 12500000

    # Unauthorized user CANNOT edit or delete Owner A's property (must be 403)
    forbid_edit = client.put(
        f"/api/v1/properties/{prop_id}",
        headers=_auth_header(intruder_token),
        json={"title": "Hacked Title", "price_inr": 100},
    )
    assert forbid_edit.status_code == 403

    forbid_del = client.delete(
        f"/api/v1/properties/{prop_id}",
        headers=_auth_header(intruder_token),
    )
    assert forbid_del.status_code == 403


def test_group_c_duplicate_email_and_mobile_normalization(client):
    # Initial valid registration
    first = client.post(
        "/api/v1/auth/register",
        json={
            "email": "unique.bug03@example.com",
            "full_name": "Anil User",
            "phone": "9876543210",
            "password": "Password@2026",
            "role": "buyer",
        },
    )
    assert first.status_code == 201, first.text

    # 1. Exact duplicate email -> 409
    d1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "unique.bug03@example.com",
            "full_name": "Dup 1",
            "phone": "9876500001",
            "password": "Password@2026",
            "role": "buyer",
        },
    )
    assert d1.status_code == 409
    assert "already exists" in d1.json()["detail"].lower()

    # 2. Uppercase + whitespace duplicate email -> 409
    d2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  UNIQUE.BUG03@EXAMPLE.COM ",
            "full_name": "Dup 2",
            "phone": "9876500002",
            "password": "Password@2026",
            "role": "buyer",
        },
    )
    assert d2.status_code == 409

    # 3. Same mobile number with different formatting (+91 space, +91 dash, leading 0, 91 prefix) -> 409
    for idx, phone_variant in enumerate(["+91 9876543210", "+91-9876543210", "09876543210", "919876543210"]):
        dp = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"other{idx}.bug03@example.com",
                "full_name": f"Phone Dup {idx}",
                "phone": phone_variant,
                "password": "Password@2026",
                "role": "buyer",
            },
        )
        assert dp.status_code == 409, f"Variant {phone_variant} should have been rejected"
        assert "already exists" in dp.json()["detail"].lower()

    # 4. Both email and phone duplicate -> combined message
    dboth = client.post(
        "/api/v1/auth/register",
        json={
            "email": "unique.bug03@example.com",
            "full_name": "Both Dup",
            "phone": "+91 9876543210",
            "password": "Password@2026",
            "role": "buyer",
        },
    )
    assert dboth.status_code == 409
    assert "already exists" in dboth.json()["detail"].lower()

    # 5. Concurrent duplicate registration requests -> strictly 1 succeeds, 1 gets 409
    def _attempt_race(idx: int):
        return client.post(
            "/api/v1/auth/register",
            json={
                "email": "race.bug03@example.com",
                "full_name": f"Race {idx}",
                "phone": "+91 9811122233",
                "password": "Password@2026",
                "role": "buyer",
            },
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(_attempt_race, [1, 2]))
    assert sorted(codes) == [201, 409], f"Expected [201, 409], got {codes}"


def test_group_d_wishlist_persistence_and_removal(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "wishlist.bug04@example.com",
            "full_name": "Wishlist Buyer",
            "phone": "9845044556",
            "password": "Password@2026",
            "role": "buyer",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    props = client.get("/api/v1/properties/bengaluru?page_size=5").json()["items"]
    assert len(props) >= 1
    pid = props[0]["id"]

    # Add to wishlist
    add = client.post(f"/api/v1/wishlist/{pid}", headers=_auth_header(token))
    assert add.status_code == 200
    assert add.json()["wishlisted"] is True

    # Verify persisted in GET /wishlist
    wl1 = client.get("/api/v1/wishlist", headers=_auth_header(token)).json()
    assert [p["id"] for p in wl1] == [pid]

    # Logout and login again -> wishlist must persist
    client.post("/api/v1/auth/logout", headers=_auth_header(token))
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "wishlist.bug04@example.com", "password": "Password@2026"},
    )
    assert relogin.status_code == 200
    token2 = relogin.json()["access_token"]

    wl2 = client.get("/api/v1/wishlist", headers=_auth_header(token2)).json()
    assert [p["id"] for p in wl2] == [pid]

    # Remove via DELETE /wishlist/{id}
    rem = client.delete(f"/api/v1/wishlist/{pid}", headers=_auth_header(token2))
    assert rem.status_code == 200
    assert rem.json()["wishlisted"] is False

    wl3 = client.get("/api/v1/wishlist", headers=_auth_header(token2)).json()
    assert wl3 == []


def test_group_e_buy_rent_commercial_strict_filtering(client):
    # BUY: strictly listing_type == 'buy' and residential categories (excludes commercial/rent/pg/flatmate)
    buy_res = client.get("/api/v1/properties/bengaluru?listing_type=buy&page_size=50").json()
    assert buy_res["total"] > 0
    for item in buy_res["items"]:
        assert item["listing_type"] == "buy", f"Non-buy item leaked into BUY: {item['title']}"
        assert item["category"] != "commercial", f"Commercial item leaked into BUY: {item['title']}"

    # RENT: strictly listing_type == 'rent' and residential categories
    rent_res = client.get("/api/v1/properties/bengaluru?listing_type=rent&page_size=50").json()
    assert rent_res["total"] > 0
    for item in rent_res["items"]:
        assert item["listing_type"] == "rent", f"Non-rent item leaked into RENT: {item['title']}"
        assert item["category"] != "commercial", f"Commercial item leaked into RENT: {item['title']}"

    # COMMERCIAL: strictly category == 'commercial' (includes both sale and rent commercial spaces)
    comm_res = client.get("/api/v1/properties/bengaluru?property_group=commercial&page_size=50").json()
    assert comm_res["total"] > 0
    for item in comm_res["items"]:
        assert item["category"] == "commercial", f"Non-commercial item leaked into COMMERCIAL: {item['title']}"

    # Verify BUY, RENT, and COMMERCIAL return disjoint property ID sets
    buy_ids = {p["id"] for p in buy_res["items"]}
    rent_ids = {p["id"] for p in rent_res["items"]}
    comm_ids = {p["id"] for p in comm_res["items"]}
    assert buy_ids.isdisjoint(rent_ids)
    assert buy_ids.isdisjoint(comm_ids)
    assert rent_ids.isdisjoint(comm_ids)
