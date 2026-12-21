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
        "/api/v1/auth/register",
        json={
            "email": "noterms@example.com",
            "full_name": "No Terms User",
            "phone": "9845099881",
            "password": "Password@2026",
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
        password="Password@2026",
        role="owner",
    )
    assert res["account_activated"] is True
    li = login_with_otp(client, identifier="withterms@example.com", password="Password@2026")
    user = li["user"]
    assert user["terms_version"] == "2026.1"
    assert user["terms_accepted_at"] is not None


def test_mobile_number_login_and_forgot_password_otp_flow(client):
    # 1. Register & activate user with mobile number
    register_verified_user(
        client,
        email="mobilelogin@example.com",
        full_name="Mobile Login User",
        phone="9845077665",
        password="InitialPass@2026",
        role="owner",
    )

    # 2. Login using mobile number + country_code + OTP
    li = login_with_otp(client, identifier="9845077665", password="InitialPass@2026", country_code="+91")
    old_refresh = li["refresh_token"]
    assert li["user"]["phone"] == "+919845077665"

    # 3. Forgot password -> Send OTP
    sms_otps: list[str] = []
    with (
        patch("app.api.v1.auth.is_sms_provider_configured", return_value=True),
        patch("app.api.v1.auth.send_sms_otp", side_effect=lambda t, c, purpose="": (sms_otps.append(c) or True, "sms_gateway")),
    ):
        send_otp = client.post(
            "/api/v1/auth/forgot-password/otp/send",
            json={"phone": "9845077665", "country_code": "+91"},
        )
        assert send_otp.status_code == 200, send_otp.text
        assert "dev_otp_preview" not in send_otp.json()
        otp_code = sms_otps[-1]

        # 4. Resend cooldown must block immediate second request (429)
        cooldown_hit = client.post(
            "/api/v1/auth/forgot-password/otp/send",
            json={"phone": "9845077665", "country_code": "+91"},
        )
        assert cooldown_hit.status_code == 429

    # 5. Wrong OTP increments attempts and fails (400)
    wrong_otp = client.post(
        "/api/v1/auth/forgot-password/otp/verify",
        json={"phone": "9845077665", "country_code": "+91", "otp_code": "000000"},
    )
    assert wrong_otp.status_code == 400

    # 6. Correct OTP returns reset_token
    ver = client.post(
        "/api/v1/auth/forgot-password/otp/verify",
        json={"phone": "9845077665", "country_code": "+91", "otp_code": otp_code},
    )
    assert ver.status_code == 200, ver.text
    reset_token = ver.json()["reset_token"]

    # 7. Reset password
    rst = client.post(
        "/api/v1/auth/forgot-password/reset",
        json={
            "reset_token": reset_token,
            "new_password": "NewSecurePass@2026",
            "confirm_password": "NewSecurePass@2026",
        },
    )
    assert rst.status_code == 200, rst.text

    # 8. Old refresh token must be revoked
    revoked_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert revoked_ref.status_code == 401

    # 9. Old password must fail, new password must succeed via mobile login
    old_li = client.post(
        "/api/v1/auth/login",
        json={"phone": "9845077665", "country_code": "+91", "password": "InitialPass@2026"},
    )
    assert old_li.status_code == 401

    # Simulate 61s elapsed since previous login OTP before logging in with new password
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select
    from app.db.session import SessionLocal
    from app.models.marketplace import RecoveryOTP

    with SessionLocal() as db:
        prev = db.scalar(select(RecoveryOTP).where(RecoveryOTP.purpose == "login_otp").order_by(RecoveryOTP.id.desc()))
        if prev:
            prev.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
            db.commit()

    new_li = login_with_otp(client, identifier="9845077665", password="NewSecurePass@2026", country_code="+91")
    assert new_li["access_token"]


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
