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

    # Switch to te-IN (Telugu), ta-IN (Tamil), and hi-IN and verify persistence + audit log
    for code in ("te-IN", "ta-IN", "hi-IN"):
        upd = client.put("/api/v1/user/language-preference", headers=headers, json={"preferred_language": code})
        assert upd.status_code == 200
        assert upd.json()["preferred_language"] == code

    meta_codes = [m["code"] for m in upd.json()["supported_languages"]]
    assert meta_codes == ["en-IN", "kn-IN", "hi-IN", "ta-IN", "te-IN"]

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

    # Verify DB cache hit for Telugu, Tamil, and bidirectional Kannada -> English
    import hashlib
    kn_source = "ವೈಟ್‌ಫೀಲ್ಡ್ ಮೆಟ್ರೋ ಬಳಿ ವಿಶಾಲವಾದ 3 BHK ಅಪಾರ್ಟ್‌ಮೆಂಟ್"
    seed_rows = [
        ("te-IN", orig, "వైట్‌ఫీల్డ్ మెట్రో దగ్గర విశాలమైన 3 BHK అపార్ట్‌మెంట్."),
        ("ta-IN", orig, "வைட்ஃபீல்ட் மெட்ரோ அருகில் விசாலமான 3 BHK அபார்ட்மெண்ட்."),
        ("en-IN", kn_source, "Spacious 3 BHK apartment near Whitefield Metro"),
    ]
    for tgt, src, tr in seed_rows:
        ck = hashlib.sha256(f"{tgt}::{src}".encode("utf-8")).hexdigest()
        db_session.add(
            ContentTranslation(
                cache_key=ck,
                target_language=tgt,
                provider="google",
                source_text=src,
                translated_text=tr,
            )
        )
    db_session.commit()

    # Bidirectional Kannada -> English cache hit (must NOT short-circuit when source is Kannada!)
    kn_to_en = client.post("/api/v1/translate", json={"text": kn_source, "target_language": "en-IN"})
    assert kn_to_en.status_code == 200
    assert kn_to_en.json()["translated"] is True
    assert kn_to_en.json()["source_language"] == "kn-IN"
    assert kn_to_en.json()["text"] == "Spacious 3 BHK apartment near Whitefield Metro"

    # Batch translate endpoint (Telugu & Tamil cache hits + deduplication)
    batch_te = client.post(
        "/api/v1/translate/batch",
        json={"texts": [orig, orig], "target_language": "te-IN"},
    )
    assert batch_te.status_code == 200
    items_te = batch_te.json()["items"]
    assert len(items_te) == 2
    assert items_te[0]["translated"] is True
    assert items_te[0]["cached"] is True
    assert "వైట్‌ఫీల్డ్" in items_te[0]["text"]

    batch_ta = client.post(
        "/api/v1/translate/batch",
        json={"texts": [orig], "target_language": "ta-IN"},
    )
    assert batch_ta.status_code == 200
    assert "வைட்ஃபீல்ட்" in batch_ta.json()["items"][0]["text"]
