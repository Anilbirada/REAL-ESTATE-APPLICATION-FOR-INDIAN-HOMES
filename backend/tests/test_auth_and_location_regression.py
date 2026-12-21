"""
Permanent Automated Regression Tests for:
1. Critical Defect 1: Registration -> Login workflow (mobile, email, normalization, session, duplicates, existing accounts)
2. Critical Defect 2: Bengaluru Zone & Locality Data Expansion (5 zones x >=20 localities, >=100 total, search & property filtering)
"""


from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models.marketplace import RecoveryOTP
from tests.conftest import register_verified_user, login_with_otp


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_registration_to_login_mobile_variants_and_session_lifecycle(client):
    # 1. Register & activate new account using mobile number (with spaces & formatting)
    register_verified_user(
        client,
        email="reg.mobile.test@example.com",
        full_name="Mobile Flow Tester",
        phone="+91 98450 66778",
        password="SecurePass@2026",
        role="buyer",
    )
    reg_data = login_with_otp(client, identifier="9845066778", password="SecurePass@2026", country_code="+91")
    assert reg_data["user"]["phone"] == "+919845066778"
    assert reg_data["access_token"]
    assert reg_data["refresh_token"]

    # 2. Verify /auth/me works immediately (session persistence)
    me = client.get("/api/v1/auth/me", headers=_auth_header(reg_data["access_token"]))
    assert me.status_code == 200
    assert me.json()["user"]["phone"] == "+919845066778"

    # 3. Log out and verify refresh token is invalidated
    lo = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": reg_data["refresh_token"]},
        headers=_auth_header(reg_data["access_token"]),
    )
    assert lo.status_code == 200
    ref_after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": reg_data["refresh_token"]},
    )
    assert ref_after_logout.status_code == 401

    # 4. Log in with Indian mobile formatting variants (clearing 60s OTP cooldown between variants)
    for variant in (
        "9845066778",
        "+919845066778",
        "+91 98450 66778",
        "+91-98450-66778",
        "09845066778",
        "919845066778",
    ):
        with SessionLocal() as db:
            for otp_row in db.scalars(select(RecoveryOTP).where(RecoveryOTP.purpose == "login_otp")).all():
                otp_row.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
            db.commit()
        resp_data = login_with_otp(client, identifier=variant, password="SecurePass@2026", country_code="+91")
        assert resp_data["user"]["email"] == "reg.mobile.test@example.com"


def test_registration_to_login_email_and_validation_cases(client):
    # 5. Register & activate another account using email (mixed case + spaces)
    register_verified_user(
        client,
        email="Email.Tester@Example.COM",
        full_name="Email Flow Tester",
        phone="9845077889",
        password="EmailPass@2026",
        role="owner",
    )

    # 6. Log in using email (uppercase/lowercase + spaces) via identifier + OTP
    li_email = login_with_otp(client, identifier="  EMAIL.TESTER@example.com  ", password="EmailPass@2026")
    assert li_email["user"]["role"] == "owner"

    # 7. Incorrect password must fail with 401
    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"identifier": "email.tester@example.com", "password": "WrongPassword@123"},
    )
    assert bad_pw.status_code == 401

    # 8. Unregistered mobile number must fail with 401
    unreg = client.post(
        "/api/v1/auth/login",
        json={"phone": "9899998888", "country_code": "+91", "password": "EmailPass@2026"},
    )
    assert unreg.status_code == 401

    # 9. Invalid mobile number must fail cleanly with 400 (at both register & login)
    bad_reg_phone = client.post(
        "/api/v1/auth/register",
        json={
            "email": "badphone@example.com",
            "full_name": "Bad Phone",
            "phone": "12345",
            "password": "Password@2026",
            "role": "buyer",
            "terms_accepted": True,
        },
    )
    assert bad_reg_phone.status_code == 400

    bad_login_phone = client.post(
        "/api/v1/auth/login",
        json={"phone": "12345", "country_code": "+91", "password": "Password@2026"},
    )
    assert bad_login_phone.status_code == 400

    # 10. Invalid email format must fail cleanly
    bad_email = client.post(
        "/api/v1/auth/login",
        json={"identifier": "invalid@email", "password": "Password@2026"},
    )
    assert bad_email.status_code == 400

    # 11. Duplicate registration blocked (same phone in different format)
    dup_phone = client.post(
        "/api/v1/auth/register",
        json={
            "email": "another.unique@example.com",
            "full_name": "Duplicate Phone",
            "phone": "09845077889",
            "password": "Password@2026",
            "role": "buyer",
            "terms_accepted": True,
        },
    )
    assert dup_phone.status_code == 409

    # 12. Existing seeded customer login still works (email & mobile + OTP)
    demo_email = login_with_otp(client, identifier="buyer@indianhomes.in", password="IndianHomes@2026")
    assert demo_email["access_token"]
    with SessionLocal() as db:
        for otp_row in db.scalars(select(RecoveryOTP).where(RecoveryOTP.purpose == "login_otp")).all():
            otp_row.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()
    demo_phone = login_with_otp(client, identifier="9800000041", password="IndianHomes@2026", country_code="+91")
    assert demo_phone["access_token"]


def test_bengaluru_location_expansion_search_and_filtering(client):
    # 1. Verify all 5 zones exist and each has >= 20 localities
    regions = client.get("/api/v1/locations/bengaluru/regions?include_localities=true").json()
    assert len(regions) == 5
    zone_slugs = {r["slug"] for r in regions}
    assert zone_slugs == {"north", "south", "east", "west", "central"}

    total_across_zones = 0
    for r in regions:
        assert r["locality_count"] >= 20, f"{r['name']} has only {r['locality_count']} localities"
        assert len(r["localities"]) == r["locality_count"]
        total_across_zones += r["locality_count"]

    assert total_across_zones >= 100

    # 2. All Bengaluru returns localities from all 5 zones with zero duplicates
    all_locs = client.get("/api/v1/locations/bengaluru/localities").json()
    assert len(all_locs) >= 100
    assert len({l["locality"].lower() for l in all_locs}) == len(all_locs)
    assert {l["region_slug"] for l in all_locs} == zone_slugs

    # 3. Search locality by typing its name
    search_locs = client.get("/api/v1/locations/bengaluru/localities?q=Koramangala").json()
    assert any(l["locality"] == "Koramangala" and l["region_slug"] == "south" for l in search_locs)

    # 4. Select a locality and filter properties -> results match selected locality
    wf_props = client.get("/api/v1/properties/bengaluru?locality_slug=whitefield").json()
    assert wf_props["total"] >= 1
    assert all(p["locality"] == "Whitefield" for p in wf_props["items"])

    # 5. Change zone -> results match selected zone
    north_props = client.get("/api/v1/properties/bengaluru?region_slug=north").json()
    assert north_props["total"] >= 15
    assert all(p["region_name"] == "North Bengaluru" for p in north_props["items"])

    # 6. Reset filters (All Bengaluru) -> returns full result set across zones
    all_props = client.get("/api/v1/properties/bengaluru?page_size=100").json()
    assert all_props["total"] >= north_props["total"]
    assert len({p["region_name"] for p in all_props["items"]}) == 5
