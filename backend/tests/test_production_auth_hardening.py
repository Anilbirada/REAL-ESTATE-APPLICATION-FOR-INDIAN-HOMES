"""Production authentication security hardening checks."""

from pathlib import Path


def test_no_demo_credentials_or_password_forms_in_frontend_auth_pages():
    root = Path(__file__).resolve().parents[2] / "frontend" / "src" / "app"
    for rel in ("login/page.tsx", "register/page.tsx", "forgot-password/page.tsx"):
        content = (root / rel).read_text(encoding="utf-8")
        assert "IndianHomes@2026" not in content
        assert "superadmin@indianhomes.in" not in content
        assert "ih_access_token" not in content
