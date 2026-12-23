"""Session management, HttpOnly cookie issuance, and refresh-token rotation with reuse detection."""

from datetime import datetime, timedelta, timezone
import secrets
from typing import Optional

from fastapi import Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME, REFRESH_COOKIE_NAME
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.models.users import User, UserSession
from app.schemas.schemas import UserOut


def serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role.name if user.role else "buyer",
        role_display=user.role.display_name if user.role else "Buyer",
        is_active=user.is_active,
        is_verified=user.is_verified,
        email_verified=bool(user.email_verified),
        mobile_verified=bool(user.mobile_verified),
        account_status=user.account_status or "active",
        is_suspended=user.is_suspended,
        is_demo=user.is_demo,
        terms_version=user.terms_version,
        terms_accepted_at=user.terms_accepted_at,
        preferred_language=(user.profile.preferred_language if user.profile and user.profile.preferred_language else "en-IN"),
        created_at=user.created_at,
    )


def set_auth_cookies(response: Response, *, access_token: str, refresh_token: str) -> str:
    """Attach HttpOnly access/refresh cookies and readable double-submit CSRF cookie."""
    secure = settings.cookies_secure
    samesite = (settings.COOKIE_SAMESITE or "lax").lower()
    domain = (settings.COOKIE_DOMAIN or "").strip() or None
    csrf_token = secrets.token_urlsafe(24)

    common = {"secure": secure, "samesite": samesite}
    if domain:
        common["domain"] = domain

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        path="/",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **common,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        path="/api",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        **common,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        path="/",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        **common,
    )
    return csrf_token


def clear_auth_cookies(response: Response) -> None:
    domain = (settings.COOKIE_DOMAIN or "").strip() or None
    kwargs = {"domain": domain} if domain else {}
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/", **kwargs)
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api", **kwargs)
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", **kwargs)
    # Clean up legacy cookie name if present
    response.delete_cookie("ih_refresh_token", path="/", **kwargs)


def create_user_session(
    db: Session,
    *,
    user: User,
    request: Request,
    response: Response,
) -> dict:
    """Create a persisted UserSession, issue short-lived access + rotating refresh JWTs, set cookies."""
    now = datetime.now(timezone.utc)
    auth_ts = int(now.timestamp())
    session_id = secrets.token_hex(16)
    role_name = user.role.name if user.role else "buyer"

    access_token = create_access_token(
        str(user.id),
        role_name,
        session_id=session_id,
        auth_time=auth_ts,
    )
    refresh_token = create_refresh_token(str(user.id), role_name, session_id=session_id)
    r_payload = decode_token(refresh_token)

    sess = UserSession(
        session_id=session_id,
        user_id=user.id,
        refresh_jti=r_payload["jti"],
        user_agent=(request.headers.get("user-agent") or "")[:300] or None,
        ip_address=request.client.host if request.client else None,
        is_revoked=False,
        auth_time=now,
        last_used_at=now,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        absolute_expires_at=now + timedelta(days=settings.SESSION_ABSOLUTE_LIFETIME_DAYS),
    )
    db.add(sess)
    db.flush()

    set_auth_cookies(response, access_token=access_token, refresh_token=refresh_token)

    return {
        "session": sess,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def revoke_other_sessions(db: Session, *, user_id: int, keep_session_id: Optional[str] = None) -> int:
    now = datetime.now(timezone.utc)
    stmt = update(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.is_revoked.is_(False),
    )
    if keep_session_id:
        stmt = stmt.where(UserSession.session_id != keep_session_id)
    res = db.execute(stmt.values(is_revoked=True, revoked_at=now))
    return res.rowcount or 0


def revoke_all_user_sessions(db: Session, *, user_id: int) -> int:
    return revoke_other_sessions(db, user_id=user_id, keep_session_id=None)
