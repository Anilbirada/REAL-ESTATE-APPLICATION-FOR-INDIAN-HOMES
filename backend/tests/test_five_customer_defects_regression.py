"""
Permanent Regression Tests for the 5 Customer-Reported Defects:
1. Unwanted photo metadata (raw filename) is NOT stored as public caption
2. Uploaded property photos display reliably via API & /uploads/properties/{filename} (even on disk miss via DB fallback)
3. Resale filter (is_resale=true) returns ONLY resale properties and excludes non-resale properties
4. My Properties (/properties/my-listings) consistently returns all owned properties across statuses with strict ownership checks
"""
from io import BytesIO
from pathlib import Path

from app.core.config import settings
from tests.conftest import login_with_otp, register_verified_user


TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _get_east_whitefield(client):
    regions = client.get("/api/v1/locations/bengaluru/regions").json()
    east = next(r for r in regions if r["slug"] == "east")
    locs = client.get(f"/api/v1/locations/bengaluru/localities?region_id={east['id']}").json()
    wf = next(l for l in locs if l["slug"] == "whitefield")
    return east["id"], wf["id"]


def test_defect_1_and_2_photo_upload_no_filename_leak_and_durable_delivery(client):
    register_verified_user(
        client,
        email="photo.owner@example.com",
        full_name="Photo Owner",
        phone="9845811122",
        password="PhotoOwner@2026!",
        role="owner",
    )
    tokens = login_with_otp(client, identifier="9845811122", password="PhotoOwner@2026!")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    reg_id, loc_id = _get_east_whitefield(client)

    prop_res = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "Photo Pipeline Test Apartment",
            "description": "Testing clean photo upload, storage, and display without raw filename leaks.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 9500000,
            "bedrooms": 3,
            "bathrooms": 2,
            "built_up_area_sqft": 1450,
            "status": "published",
        },
    )
    assert prop_res.status_code == 201, prop_res.text
    prop = prop_res.json()

    up1 = client.post(
        f"/api/v1/properties/{prop['id']}/images",
        headers=headers,
        files={"file": ("IMG_20261221_SECRET_RAW_NAME.png", BytesIO(TINY_PNG), "image/png")},
    )
    up2 = client.post(
        f"/api/v1/properties/{prop['id']}/images",
        headers=headers,
        files={"file": ("WhatsApp_Image_2026_2.png", BytesIO(TINY_PNG), "image/png")},
    )
    assert up1.status_code == 201 and up2.status_code == 201
    img1 = up1.json()
    img2 = up2.json()
    assert "caption" not in img1 or img1.get("caption") is None

    # Verify detail & my-listings both return the uploaded images cleanly without raw filenames in caption
    detail = client.get(f"/api/v1/properties/{prop['slug']}").json()
    assert len(detail["images"]) == 2
    assert detail["primary_image"] == img1["image_url"]
    assert all(im["caption"] is None for im in detail["images"])

    my_list = client.get("/api/v1/properties/my-listings", headers=headers).json()
    mine = next(p for p in my_list if p["id"] == prop["id"])
    assert mine["primary_image"] == img1["image_url"]

    # Verify image URL serves 200 OK
    r_disk = client.get(img1["image_url"])
    assert r_disk.status_code == 200
    assert r_disk.content == TINY_PNG

    # Delete local disk file to simulate serverless /tmp miss -> must still serve 200 from DB fallback
    disk_file = Path(settings.UPLOAD_DIR) / "properties" / Path(img1["image_url"]).name
    if disk_file.exists():
        disk_file.unlink()
    r_db = client.get(img1["image_url"])
    assert r_db.status_code == 200
    assert r_db.content == TINY_PNG


def test_defect_3_resale_filter_returns_only_resale_properties(client):
    register_verified_user(
        client,
        email="resale.owner@example.com",
        full_name="Resale Owner",
        phone="9845822233",
        password="ResaleOwner@2026!",
        role="owner",
    )
    tokens = login_with_otp(client, identifier="9845822233", password="ResaleOwner@2026!")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    reg_id, loc_id = _get_east_whitefield(client)

    resale_prop = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "Genuine Resale Flat in Whitefield",
            "description": "Genuine resale 3 BHK flat ready to move.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 10500000,
            "bedrooms": 3,
            "bathrooms": 2,
            "built_up_area_sqft": 1500,
            "building_age": "5 Years",
            "is_resale": True,
            "status": "published",
        },
    ).json()

    new_prop = client.post(
        "/api/v1/properties/free-post",
        headers=headers,
        json={
            "title": "Brand New Non-Resale Flat in Whitefield",
            "description": "Brand new apartment, not a resale listing.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 10500000,
            "bedrooms": 3,
            "bathrooms": 2,
            "built_up_area_sqft": 1500,
            "building_age": "New Building",
            "is_resale": False,
            "status": "published",
        },
    ).json()

    res = client.get("/api/v1/properties/bengaluru?is_resale=true&page_size=50").json()
    ids = {p["id"] for p in res["items"]}
    assert resale_prop["id"] in ids
    assert new_prop["id"] not in ids
    assert all(p["is_resale"] is True for p in res["items"])


def test_defect_4_my_properties_consistency_and_ownership_isolation(client):
    register_verified_user(
        client,
        email="owner.a@example.com",
        full_name="Customer Alpha",
        phone="9845833344",
        password="OwnerAlpha@2026!",
        role="owner",
    )
    register_verified_user(
        client,
        email="owner.b@example.com",
        full_name="Customer Beta",
        phone="9845844455",
        password="OwnerBeta@2026!",
        role="owner",
    )
    h_a = {"Authorization": f"Bearer {login_with_otp(client, identifier='9845833344', password='OwnerAlpha@2026!')['access_token']}"}
    h_b = {"Authorization": f"Bearer {login_with_otp(client, identifier='9845844455', password='OwnerBeta@2026!')['access_token']}"}
    reg_id, loc_id = _get_east_whitefield(client)

    p1 = client.post(
        "/api/v1/properties/free-post",
        headers=h_a,
        json={
            "title": "Alpha Published Home",
            "description": "Published property owned by Customer Alpha.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 8500000,
            "built_up_area_sqft": 1200,
            "status": "published",
        },
    ).json()
    p2 = client.post(
        "/api/v1/properties/free-post",
        headers=h_a,
        json={
            "title": "Alpha Draft Home",
            "description": "Draft property owned by Customer Alpha.",
            "listing_type": "rent",
            "category": "apartment",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 35000,
            "built_up_area_sqft": 1100,
            "status": "draft",
        },
    ).json()
    pb = client.post(
        "/api/v1/properties/free-post",
        headers=h_b,
        json={
            "title": "Beta Exclusive Home",
            "description": "Property owned by Customer Beta.",
            "listing_type": "buy",
            "category": "villa",
            "region_id": reg_id,
            "location_id": loc_id,
            "price_inr": 25000000,
            "built_up_area_sqft": 2600,
            "status": "published",
        },
    ).json()

    list_a = client.get("/api/v1/properties/my-listings", headers=h_a).json()
    ids_a = {p["id"] for p in list_a}
    assert p1["id"] in ids_a
    assert p2["id"] in ids_a
    assert pb["id"] not in ids_a

    # Beta cannot edit Alpha's property
    forbid = client.put(
        f"/api/v1/properties/{p1['id']}",
        headers=h_b,
        json={"title": "Unauthorized Edit"},
    )
    assert forbid.status_code == 403
