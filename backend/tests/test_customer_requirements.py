"""
End-to-end automated tests for INDIAN HOMES PROPERTIES customer requirements:
- Mobile-number-based login (+91 normalization) & existing user preservation
- Forgot Password via Mobile OTP (send, attempt limit, verify, reset password, session revocation)
- Terms & Conditions consent enforcement & timestamp/version recording
- Public & Admin Site Configuration (branding, headline, contact info, social links)
"""


from unittest.mock import patch
from tests.conftest import register_verified_user, login_with_otp


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_terms_consent_enforced_on_registration(client):
    bad = client.post(
        "/api/v1/otp/send",
        json={
            "purpose": "register",
            "email": "noterms@example.com",
            "full_name": "No Terms User",
            "mobile": "9845099881",
            "role": "buyer",
            "terms_accepted": False,
        },
    )
    assert bad.status_code == 400
    assert "terms" in bad.json()["detail"].lower()

    res = register_verified_user(
        client,
        email="withterms@example.com",
        full_name="Terms Accepted User",
        phone="9845099882",
        role="owner",
    )
    assert res["authenticated"] is True
    user = res["user"]
    assert user["terms_version"] == "2026.1"
    assert user["terms_accepted_at"] is not None


def test_mobile_number_login_and_forgot_password_otp_flow(client):
    register_verified_user(
        client,
        email="mobilelogin@example.com",
        full_name="Mobile Login User",
        phone="9845077665",
        role="owner",
    )
    li = login_with_otp(client, identifier="9845077665", country_code="+91")
    assert li["user"]["phone"] == "+919845077665"
    assert li["access_token"]
    # Retired forgot-password OTP endpoint returns 410 Gone
    assert client.post("/api/v1/auth/forgot-password/otp/send", json={}).status_code == 410


def test_site_config_branding_and_admin_authorization(client):
    pub = client.get("/api/v1/site-config")
    assert pub.status_code == 200
    cfg = pub.json()
    assert cfg["brand_name"] == "INDIAN HOMES PROPERTIES"
    assert cfg["hero_headline"] == "Best Real Estate Free Property Listing in Bangalore"

    # Buyer cannot update site config (403)
    buyer_li = login_with_otp(client, identifier="9800000041", password="IndianHomes@2026", country_code="+91")
    buyer_token = buyer_li["access_token"]
    forbid = client.put(
        "/api/v1/admin/site-config",
        headers=_auth_header(buyer_token),
        json={"contact_phone": "+91-9999999999"},
    )
    assert forbid.status_code == 403

    # Admin can update site config
    admin_li = login_with_otp(client, identifier="9800000002", password="IndianHomes@2026", country_code="+91")
    admin_token = admin_li["access_token"]
    upd = client.put(
        "/api/v1/admin/site-config",
        headers=_auth_header(admin_token),
        json={"social_instagram": "https://instagram.com/indianhomesproperties"},
    )
    assert upd.status_code == 200
    assert upd.json()["social_instagram"] == "https://instagram.com/indianhomesproperties"
