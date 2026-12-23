import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models.system import AuditLog, ContentTranslation
from app.models.users import User, Role


@pytest.fixture()
def db_session(seeded_db):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _create_user(db_session, *, full_name: str, phone: str, role_name: str = "buyer"):
    role = db_session.scalar(select(Role).where(Role.name == role_name))
    u = User(
        full_name=full_name,
        phone=phone,
        normalized_mobile=phone,
        role_id=role.id,
        is_active=True,
        is_verified=True,
        mobile_verified=True,
        account_status="active",
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    token = create_access_token(u.id, role_name)
    return u, {"Authorization": f"Bearer {token}"}


def test_user_language_preference_persistence_and_validation(client, db_session):
    # Unauthenticated blocked
    assert client.get("/api/v1/user/language-preference").status_code == 401
    assert client.put("/api/v1/user/language-preference", json={"preferred_language": "kn-IN"}).status_code == 401

    user, headers = _create_user(db_session, full_name="Kannada User", phone="+919845881101")

    # Defaults to en-IN
    r0 = client.get("/api/v1/user/language-preference", headers=headers)
    assert r0.status_code == 200
    assert r0.json()["preferred_language"] == "en-IN"

    # Reject unsupported language
    bad = client.put("/api/v1/user/language-preference", headers=headers, json={"preferred_language": "fr-FR"})
    assert bad.status_code == 400

    # Save kn-IN and verify persistence via GET + /auth/me (cross-device sync)
    upd_kn = client.put("/api/v1/user/language-preference", headers=headers, json={"preferred_language": "kn-IN"})
    assert upd_kn.status_code == 200
    assert upd_kn.json()["preferred_language"] == "kn-IN"

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["preferred_language"] == "kn-IN"

    # Switch to hi-IN and verify audit log
    upd_hi = client.put("/api/v1/user/language-preference", headers=headers, json={"preferred_language": "hi-IN"})
    assert upd_hi.status_code == 200
    assert upd_hi.json()["preferred_language"] == "hi-IN"

    audit = db_session.scalar(
        select(AuditLog).where(AuditLog.user_id == user.id, AuditLog.action == "user.language_preference_update")
    )
    assert audit is not None


def test_dynamic_translation_fallback_and_cache(client, db_session):
    # Unsupported target language rejected
    bad = client.post("/api/v1/translate", json={"text": "Spacious 3 BHK in Whitefield", "target_language": "de-DE"})
    assert bad.status_code == 400

    # Without external provider configured, returns honest fallback without faking translation
    orig = "Spacious 3 BHK apartment near Whitefield Metro, Bengaluru."
    res = client.post("/api/v1/translate", json={"text": orig, "target_language": "kn-IN"})
    assert res.status_code == 200
    body = res.json()
    assert body["translated"] is False
    assert body["provider_configured"] is False
    assert body["text"] == orig

    # Verify DB cache hit returns cached translation cleanly
    import hashlib
    cache_key = hashlib.sha256(f"hi-IN::{orig}".encode("utf-8")).hexdigest()
    db_session.add(
        ContentTranslation(
            cache_key=cache_key,
            target_language="hi-IN",
            provider="google",
            source_text=orig,
            translated_text="व्हाइटफील्ड मेट्रो, बेंगलुरु के पास विशाल 3 BHK अपार्टमेंट।",
        )
    )
    db_session.commit()

    cached_res = client.post("/api/v1/translate", json={"text": orig, "target_language": "hi-IN"})
    assert cached_res.status_code == 200
    cb = cached_res.json()
    assert cb["translated"] is True
    assert cb["cached"] is True
    assert cb["machine_translated"] is True
    assert "बेंगलुरु" in cb["text"]
