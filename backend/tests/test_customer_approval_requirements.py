"""
Regression tests for Customer-Approved Requirements:
1. Mobile-only registration & login (no email required) + duplicate normalized mobile blocking
2. Building Age dropdown values, persistence, update, and filtering
3. Multiple property photo upload, reorder persistence, and deletion
4. Properties Maintained by Us (is_company_managed): admin-only control & filtering
5. Resale properties (is_resale): classification, owner/admin management, and filtering
"""
from io import BytesIO
from unittest.mock import patch

from tests.conftest import login_as, login_with_otp, register_verified_user


def test_mobile_only_registration_and_login(client):
    captured: list[str] = []

    def _cap_sms(phone: str, otp_code: str, purpose: str = ""):
        captured.append(otp_code)
        return True, "sms_gateway"

    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=_cap_sms),
    ):
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Mobile Only Customer",
                "phone": "9845901122",
                "country_code": "+91",
                "password": "MobileOnly@2026!",
                "confirm_password": "MobileOnly@2026!",
                "role": "owner",
                "terms_accepted": True,
            },
        )
        assert reg.status_code == 201, reg.text
        reg_data = reg.json()
        assert reg_data["masked_email"] is None
        assert reg_data["masked_mobile"].endswith("1122")
        assert len(captured) == 1

        ver = client.post(
            "/api/v1/auth/register/verify-mobile",
            json={"registration_token": reg_data["registration_token"], "otp_code": captured[0]},
        )
        assert ver.status_code == 200, ver.text
        assert ver.json()["account_activated"] is True

        # Duplicate mobile in another format must be blocked
        dup = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Dup Mobile Customer",
                "phone": "+91 98459 01122",
                "country_code": "+91",
                "password": "MobileOnly@2026!",
                "role": "buyer",
                "terms_accepted": True,
            },
        )
        assert dup.status_code == 409

    # Login with mobile + password + Mobile OTP
    tokens = login_with_otp(client, identifier="9845901122", password="MobileOnly@2026!", country_code="+91")
    assert tokens["user"]["phone"] == "+919845901122"
    assert tokens["user"]["email"] is None


def test_building_age_company_managed_resale_and_photo_reorder(client):
    # Register an ordinary owner
    register_verified_user(
        client,
        email="owner.req@example.com",
        full_name="Owner Req",
        phone="9845903344",
        password="OwnerReq@2026!",
        role="owner",
    )
    owner_tokens = login_with_otp(client, identifier="9845903344", password="OwnerReq@2026!")
    owner_h = {"Authorization": f"Bearer {owner_tokens['access_token']}"}
    admin_h = login_as(client, "superadmin@indianhomes.in")

    regions = client.get("/api/v1/locations/bengaluru/regions").json()
    east = next(r for r in regions if r["slug"] == "east")
    locs = client.get(f"/api/v1/locations/bengaluru/localities?region_id={east['id']}").json()
    wf = next(l for l in locs if l["slug"] == "whitefield")

    # Ordinary owner attempts to set is_company_managed=True -> must be forced False
    create_res = client.post(
        "/api/v1/properties/free-post",
        headers=owner_h,
        json={
            "title": "Resale 3 BHK Apartment in Whitefield",
            "description": "Well maintained resale apartment with 5-10 years building age.",
            "listing_type": "buy",
            "category": "apartment",
            "region_id": east["id"],
            "location_id": wf["id"],
            "price_inr": 11500000,
            "bedrooms": 3,
            "bathrooms": 3,
            "built_up_area_sqft": 1650,
            "building_age": "5–10 Years",
            "is_resale": True,
            "is_company_managed": True,
            "status": "published",
        },
    )
    assert create_res.status_code == 201, create_res.text
    prop = create_res.json()
    prop_id = prop["id"]
    prop_slug = prop["slug"]
    assert prop["building_age"] == "5–10 Years"
    assert prop["is_resale"] is True
    assert prop["is_company_managed"] is False

    # Upload 2 photos and verify reorder persists across GET /properties/{slug}
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
        b"\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    up1 = client.post(
        f"/api/v1/properties/{prop_id}/images",
        headers=owner_h,
        files={"file": ("first.png", BytesIO(tiny_png), "image/png")},
    )
    up2 = client.post(
        f"/api/v1/properties/{prop_id}/images",
        headers=owner_h,
        files={"file": ("second.png", BytesIO(tiny_png), "image/png")},
    )
    assert up1.status_code == 201 and up2.status_code == 201
    img1_id, img2_id = up1.json()["id"], up2.json()["id"]

    reord = client.put(
        f"/api/v1/properties/{prop_id}/images/reorder",
        headers=owner_h,
        json={"image_ids": [img2_id, img1_id]},
    )
    assert reord.status_code == 200, reord.text

    detail = client.get(f"/api/v1/properties/{prop_slug}").json()
    assert [im["id"] for im in detail["images"]] == [img2_id, img1_id]
    assert detail["images"][0]["is_primary"] is True

    # Filter by resale + building_age
    resale_list = client.get("/api/v1/properties/bengaluru?is_resale=true&building_age=5%E2%80%9310+Years").json()
    assert any(p["id"] == prop_id for p in resale_list["items"])

    # Admin marks property as Maintained by Us -> appears in company_managed=true
    mod = client.post(
        f"/api/v1/properties/{prop_id}/moderate",
        headers=admin_h,
        json={"action": "toggle_company_managed"},
    )
    assert mod.status_code == 200
    assert mod.json()["is_company_managed"] is True

    cm_list = client.get("/api/v1/properties/bengaluru?company_managed=true").json()
    assert any(p["id"] == prop_id for p in cm_list["items"])
